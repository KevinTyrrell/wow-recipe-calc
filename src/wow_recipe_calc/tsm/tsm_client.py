#  Copyright (C) 2026  Kevin Tyrrell
#  GUI-driven WoW profession analyzer for material aggregation, cost calculation, and optimized crafting sequences
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program.  If not, see <https://www.gnu.org/licenses/>

from __future__ import annotations

import io
import logging

from urllib.request import Request, urlopen
from urllib.error import URLError
from urllib.parse import quote
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType as FrozenDict
from typing import Mapping, Optional, Any, Callable, TextIO, NamedTuple
from datetime import datetime
from csv import DictReader as CSVReader
from collections.abc import Iterator

from wow_recipe_calc.env.project import Project
from wow_recipe_calc.tsm.realm import Realm
from wow_recipe_calc.tsm.cache import CacheStore, CacheEntry
from wow_recipe_calc.env.constants import FILE_ENCODING
from wow_recipe_calc.util.utils import unix_ts, parse_utc_timestamp

logger = logging.getLogger(__name__)

type RealmSlug = tuple[str, str, str]

_ROW_CONVERSION_TBL: dict[str, Callable[[str], Any]] = {
    "itemId": int,
    "name": str,
    "marketValue": int,
    "minBuyout": int,
    "recent": int,
    "historical": int,
    "updatedAt": parse_utc_timestamp,
}


@dataclass(frozen = True, slots = True)
class ItemPrice:
    item_id: int
    name: str
    market_value: int
    min_buyout: int
    recent: int
    historical: int
    updated_at: datetime

class CurrencyCoins(NamedTuple):
    gold: int
    silver: int
    copper: int

    @staticmethod
    def by_copper(copper: int) -> CurrencyCoins:
        """
        :param copper: Total copper to be translated to parts
        :return: Coins by parts (gold, silver, copper)
        """
        if copper < 100:
            return CurrencyCoins(0, 0, copper)
        rem_coins, copper_rem = divmod(copper, 100)
        if rem_coins < 100:
            return CurrencyCoins(0, rem_coins, copper_rem)
        gold, silver = divmod(rem_coins, 100)
        return CurrencyCoins(gold, silver, copper_rem)


class PriceData:
    def __init__(self, items: Mapping[int, ItemPrice]) -> None:
        """
        :param items: Map of Item ID -> ItemPrice information
        """
        self.__items: Mapping[int, ItemPrice] = FrozenDict(items)
        self.__names: Mapping[str, ItemPrice] = FrozenDict({  # reverse map, by name
            item.name.casefold(): item for item in items.values() })

    def get(self, item_id: int) -> Optional[ItemPrice]:
        """
        :param item_id: Item ID to be queried
        :return: Pricing information for the item if present, or None
        """
        return self.__items.get(item_id)

    def get_by_name(self, name: str) -> Optional[ItemPrice]:
        """
        :param name: Item name to be queried
        :return: Pricing information for the item if present, or None
        """
        return self.__names.get(name.casefold())

    def __contains__(self, item_id: int) -> bool:
        return item_id in self.__items
    def __len__(self) -> int:
        return len(self.__items)


class TSMClient:
    _CACHE_DIR_NAME: str = "realm-pricing"
    _CACHE_STALE_THRESH_SECS: int = 4 * 60 * 60
    _REQUEST_TIMEOUT: int = 20

    _ENDPOINT_FMT: str = "https://public-data.tradeskillmaster.com/{game}/{region}/realm/{realm}/items.csv"

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        if cache_dir is None:
            cache_dir: Path = Project.cache_root()
        elif not cache_dir.is_dir():
            raise ValueError(f"pricing cache dir path was not a directory: {cache_dir}")
        self.__store: CacheStore = CacheStore(cache_dir / self._CACHE_DIR_NAME)
        self.__store.prune(unix_ts() - self._CACHE_STALE_THRESH_SECS)  # purge old entries

    def load(self, realm: Realm) -> PriceData:
        """
        :param realm: Realm to be queried
        :return: Pricing information of all known items from TSM API
        """
        slugs: RealmSlug = realm.slugify()
        pricing: Optional[PriceData] = self._prices_data_from_cache(slugs)
        if pricing is not None: return pricing
        data: bytes = self._download(slugs)
        pricing: PriceData = self._prices_data_from_response(data)
        self.__store.save(slugs, data, unix_ts())
        return pricing

    @staticmethod
    def _parse_prices_csv(file: TextIO) -> PriceData:  # file or datastream to PriceData instance
        items: dict[int, ItemPrice] = dict()
        for row in CSVReader(file):
            values: Iterator[Any] = (converter(row[column])
                                     for column, converter in _ROW_CONVERSION_TBL.items())
            price: ItemPrice = ItemPrice(*values)
            items[price.item_id] = price
        if not items: raise ValueError("CSV price data was empty")
        return PriceData(FrozenDict(items))

    def _prices_data_from_cache(self, slugs: RealmSlug) -> Optional[PriceData]:  # attempt to retrieve from cache
        cached: Optional[CacheEntry] = self.__store.get(slugs)
        if cached is None: return None
        if unix_ts() - cached.timestamp >= self._CACHE_STALE_THRESH_SECS:
            self.__store.discard(cached)
            return None
        try:
            with cached.path.open("r", newline = "", encoding = FILE_ENCODING) as file:
                return self._parse_prices_csv(file)
        except (OSError, ValueError) as err:
            logger.warning("failed to read cached pricing for %s: %s", slugs, err)
            self.__store.discard(cached)
            return None

    def _prices_data_from_response(self, body: bytes) -> PriceData:  # retrieve data from response payload
        try:
            with io.TextIOWrapper(io.BytesIO(body), encoding = FILE_ENCODING) as file:
                return self._parse_prices_csv(file)
        except (UnicodeDecodeError, ValueError) as err:
            raise ValueError(f"invalid pricing response: {err}") from err

    def _download(self, slugs: RealmSlug) -> bytes:  # request pricing from TSM API
        game, region, realm = (quote(s, safe = "-") for s in slugs)  # non-ASCII-safe
        url: str = self._ENDPOINT_FMT.format(game = game, region = region, realm = realm)
        req: Request = Request(url, headers = { "User-Agent": Project.name() })
        with urlopen(req, timeout = self._REQUEST_TIMEOUT) as response:
            return response.read()
