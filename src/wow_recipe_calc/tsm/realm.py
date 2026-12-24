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

from collections import defaultdict
from dataclasses import dataclass
from typing import Optional, Mapping, Callable
from threading import Lock as Mutex
from csv import DictReader as CSVReader
from types import MappingProxyType as FrozenDict
from pathlib import Path

from wow_recipe_calc.env.project import Project
from wow_recipe_calc.env.constants import FILE_ENCODING, REALM_DIR_NAV
from wow_recipe_calc.util.enum_utils import LabelReverseEnum

_SLUG_TRANS_TABLE: dict[int, Optional[str]] = str.maketrans({
    "-": None, "'": None, "(": None, ")": None, " ": "-" })


class _TsmEnum(LabelReverseEnum):
    def __init__(self, key: str, slug: str, label: Optional[str] = None) -> None:
        super().__init__(key, label)
        self.__slug: str = slug

    @property
    def slug(self) -> str: return self.__slug


class Region(_TsmEnum):
    KR = ("KR", "kr", "Korea")
    TW = ("TW", "tw", "Taiwan")
    US = ("US", "us", "United States")
    EU = ("EU", "eu", "Europe")


class Faction(_TsmEnum):
    HORDE = ("Horde", "horde")
    ALLIANCE = ("Alliance", "alliance")


class Variant(_TsmEnum):
    HC = ("Hardcore", "hc")
    SOD = ("Season of Discovery", "sod")
    FRESH = ("Anniversary", "fresh")
    ERA = ("Era", "era")


class Game(_TsmEnum):
    RETAIL = ("Retail", "retail")
    PROGRESSION = ("Progression", "classic-progression", None, frozenset(Faction))
    CLASSIC = ("Classic", "classic", None, frozenset(Faction), frozenset(Variant))
    FOREVER = ("Forever", "forever", None, frozenset(Faction))

    def __init__(self, key: str, slug: str, label: Optional[str] = None,
                 factions: frozenset[Faction] = frozenset(), variants: frozenset[Variant] = frozenset()):
        super().__init__(key, slug, label)
        self.__factions = factions
        self.__variants = variants

    @property
    def factions(self) -> frozenset[Faction]:
        """
        :return: Factions which the game allows
        """
        return self.__factions

    @property
    def variants(self) -> frozenset[Variant]:
        """
        :return: Game variants which the game supports
        """
        return self.__variants


@dataclass(frozen = True, slots = True)
class Realm:
    game: Game
    region: Region
    name: str

    def slugify(self) -> tuple[str, str, str]:
        """
        :return: Three slugs of the realm (game, region, name)
        """
        return self.game.slug, self.region.slug, self.name.lower().translate(_SLUG_TRANS_TABLE)


@dataclass(frozen = True, slots = True)
class FactionRealm(Realm):
    faction: Faction

    def slugify(self) -> tuple[str, str, str]:
        game, region, name = super().slugify()
        return game, region, f"{name}-{self.faction.slug}"


@dataclass(frozen = True, slots = True)
class RulesetRealm(FactionRealm):
    variant: Variant

    def slugify(self) -> tuple[str, str, str]:
        if self.variant == Variant.ERA:
            return super().slugify()
        game, region, name = super().slugify()
        return game, f"{region}-{self.variant.slug}", name


type RealmDatabase = Mapping[Game, Mapping[Region, tuple[Realm, ...]]]


class RealmCatalog:
    _INIT_FLAG: str= "_initialized"
    _CSV_NAME_FMT: str = "realm-names-{game}.csv"

    _lock: Mutex = Mutex()
    _instance: Optional[RealmCatalog] = None

    def __new__(cls, *args, **kwargs) -> RealmCatalog:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        if cls._instance is None:  # likely impossible, linter defense
            raise RuntimeError("realm catalog could be instantiated")
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, self._INIT_FLAG, False): return
        self.__realms: RealmDatabase = self._load()
        setattr(self, self._INIT_FLAG, True)

    @property
    def realms(self) -> RealmDatabase:
        """
        :return: Loaded, parsed, & bucketed mappings of realm tuples
        """
        return self.__realms

    def _create_realm_factory(self, columns: int) -> Callable[..., Realm]:
        match columns:
            case 2:  # retail realm schema
                def factory(game: Game, reg: str, name: str, *_: str) -> Realm:
                    return Realm(game, self._parse_region(reg), name)
            case 3:  # classic realm schema
                def factory(game: Game, reg: str, name: str, *attributes: str) -> FactionRealm:
                    return FactionRealm(game, self._parse_region(reg), name, self._parse_faction(*attributes))
            case 4:  # classic ruleset realm schema
                def factory(game: Game, reg: str, name: str, *attributes: str) -> RulesetRealm:
                    region: Region = self._parse_region(reg)
                    faction: Faction = self._parse_faction(attributes[0])
                    variant: Variant = self._parse_variant(attributes[1])
                    return RulesetRealm(game, region, name, faction, variant)
            case _: raise ValueError(f"unsupported column count: {columns}")
        return factory

    def _parse_csv(self, game: Game, reader: CSVReader) -> Mapping[Region, tuple[Realm, ...]]:
        if reader.fieldnames is None:
            raise ValueError(f"csv {game._.slug} is missing header row")
        bucket: defaultdict[Region, list[Realm]] = defaultdict(list)
        cb: Callable[..., Realm] = self._create_realm_factory(len(reader.fieldnames))
        for row in reader:
            reg, name, *attributes = row.values()
            realm: Realm = cb(game, reg, name, *attributes)
            bucket[realm.region].append(realm)
        return FrozenDict({ k: tuple(v) for k, v in bucket.items() })

    def _load(self) -> RealmDatabase:
        buckets: dict[Game, Mapping[Region, tuple[Realm, ...]]] = dict()
        for game in Game:
            filename: str = self._CSV_NAME_FMT.format(game = game.slug)
            path: Path = Project.resource_root() / REALM_DIR_NAV / filename
            with open(path, newline = "", encoding = FILE_ENCODING) as file:
                buckets[game] = self._parse_csv(game, CSVReader(file))
        return FrozenDict(buckets)

    @staticmethod
    def _parse_region(reg: str) -> Region:
        region: Optional[Region] = Region.reverse_map.get(reg)
        if region is None: raise ValueError(f"invalid region identifier: {reg}")
        return region

    @staticmethod
    def _parse_faction(fact: str) -> Faction:
        faction: Optional[Faction] = Faction.reverse_map.get(fact)
        if faction is None: raise ValueError(f"invalid faction identifier: {fact}")
        return faction

    @staticmethod
    def _parse_variant(var: str) -> Variant:
        variant: Optional[Variant] = Variant.reverse_map.get(var)
        if variant is None: raise ValueError(f"invalid variant identifier: {var}")
        return variant
