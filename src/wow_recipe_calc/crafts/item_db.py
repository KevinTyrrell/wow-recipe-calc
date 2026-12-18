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
#  along with this program.  If not, see <https://www.gnu.org/licenses/>.

from collections.abc import Iterator
from dataclasses import dataclass
from logging import Logger, getLogger
from pathlib import Path
from typing import Callable, Optional, Protocol

from wow_recipe_calc.util.container.json_wrapper import MutableDictFile

logger: Logger = getLogger(__name__)


class ItemNameSource(Protocol):
    def get_item_name(self, item_id: int) -> Optional[str]: ...  # fetching protocol for missing items


@dataclass(frozen = True, slots = True)
class Item:
    item_id: int
    name: str
    formal: str


class ItemDB:
    def __init__(self, path: Path, requester: ItemNameSource) -> None:
        """
        :param path: Path to where the ItemDB JSON file should be stored
        :param requester: Protocol to retrieve missing item names
        """
        self.__requester: ItemNameSource = requester
        self.__jso: MutableDictFile = MutableDictFile(path)  # case-sensitive item name -> item ID
        self.__by_id: dict[int, Item] = dict()
        self.__by_name: dict[str, Item] = dict()  # case-insensitive
        self.__save: Callable[[], None] = self._no_op
        self._load_from_storage()

    def item(self, by: int | str) -> Optional[Item]:
        """
        Attempts to find item information by Item ID or name

        This is identical to `self[by]`, except no call to the client
        callback constructor parameter will be made if item is not found.

        :param by: Item ID or item name (case-insensitive) to query with
        :return: Item corresponding to the name or item ID, or None
        """
        if isinstance(by, int):
            return self.__by_id.get(by)
        return self.__by_name.get(self._format_name(by))

    def id(self, item_name: str) -> int:
        """
        :param item_name: Name of the item to query with
        :return: ID of the item, corresponding to the name
        """
        return self[self._format_name(item_name)].item_id

    def name(self, item_id: int) -> str:
        """
        :param item_id: Item ID of the item to query with
        :return: Name of the item, corresponding to the ID
        """
        return self[item_id].name

    def formal(self, item_id: int) -> str:
        """
        :param item_id: Item ID of the item to query with
        :return: Formal name of the item, corresponding to the ID
        """
        return self[item_id].formal

    def save(self) -> None:
        """
        Saves the ItemDB to disk, only if changes have been made
        """
        self.__save()

    def _load_from_storage(self) -> None:
        try:
            self.__jso.load()
        except FileNotFoundError:
            logger.info("no existing ItemDB found: %s", self.__jso.path); return
        except ValueError as err:  # invalid JSON/corrupt file
            logger.critical("error reading ItemDB: %s, %s", self.__jso.path, err); raise
        reverse: dict[int, str] = dict()
        for k, v in self.__jso.items():
            if v in reverse: raise ValueError(f"loaded ItemDB is not one-to-one: "
                                              f"Item ID: {v}, Item Names: ({reverse[v]}, {k})")
            reverse[v] = k
            self._add_item(v, self._format_name(k), k)

    def _save_to_storage(self) -> None:
        try:
            self.__jso.save()
        except OSError:
            logger.exception("failed to save ItemDB: %s", self.__jso.path)
        else:
            logger.info("successfully saved ItemDB: %s", self.__jso.path)
            self.__save = self._no_op

    def _request_name(self, item_id: int) -> tuple[str, str]:  # formal name, casefold name
        try:
            name: Optional[str] = self.__requester.get_item_name(item_id)
        except OSError as err:  # variety of requesting errors
            raise LookupError(f"item {item_id}: server unavailable ({err})") from err
        if name is None: raise LookupError(f"requester unable to resolve name for item: {item_id}")
        base: str = self._format_name(name)
        if not base: raise LookupError(f"resolved name was empty for item: {item_id}")
        return name, base

    def _learn(self, item_id: int) -> Item:
        formal, name = self._request_name(item_id)  # call the protocol
        existing: Optional[int] = self.__jso.get(formal)
        if existing is not None:
            raise ValueError(f"retrieved item name was already present: {formal}->{existing}")
        self.__jso[formal] = item_id
        self.__save = self._save_to_storage  # we've added a new element, thus save is needed
        return self._add_item(item_id, name, formal)

    def _add_item(self, item_id: int, name: str, formal: str) -> Item:
        item: Item = Item(item_id, name, formal)
        self.__by_id[item_id] = item
        self.__by_name[name] = item
        return item

    def __getitem__(self, ref: int | str) -> Item:
        if isinstance(ref, str):
            item: Optional[Item] = self.__by_name.get(self._format_name(ref))
            if item is not None: return item
            raise LookupError(f"unknown item name: {ref!r}")
        item: Optional[Item] = self.__by_id.get(ref)
        if item is not None: return item
        return self._learn(ref)

    def __len__(self) -> int: return len(self.__by_id)
    def __iter__(self) -> Iterator[Item]: return iter(self.__by_id.values())
    def __contains__(self, ref: object) -> bool:
        return isinstance(ref, (int, str)) and self.find(ref) is not None

    @staticmethod
    def _format_name(name: str) -> str: return name.strip().casefold()
    @staticmethod
    def _no_op() -> None:
        pass  # sentinel, prevents unneeded saving operations
