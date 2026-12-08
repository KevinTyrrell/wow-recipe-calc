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
from typing import Optional, Any, Self, Mapping, Iterator, Callable
from enum import Enum
from threading import Lock as Mutex
from csv import DictReader as CSVReader
from pathlib import Path

from wow_recipe_calc.env.project import Project
from wow_recipe_calc.env.constants import FILE_ENCODING


class _LabeledEnum(Enum):
    reverse_map: Mapping[str, Self]

    def __init__(self, slug: str, code: str, label: Optional[str] = None) -> None:
        self.slug: str = slug
        self.code: str = code
        self.label: str = code if label is None else code

    def __init_subclass__(cls, **kwargs: Any) -> None:  # allow enum lookup by code
        super().__init_subclass__(**kwargs)
        cls.reverse_map = { member.code: member for member in cls }


class Region(_LabeledEnum):
    KR = ("kr", "KR", "Korea")
    TW = ("tw", "TW", "Taiwan")
    US = ("us", "US", "United States")
    EU = ("eu", "EU", "Europe")


class Faction(_LabeledEnum):
    HORDE = ("horde", "Horde")
    ALLIANCE = ("alliance", "Alliance")


class Variant(_LabeledEnum):
    HC = ("hc", "Hardcore")
    SOD = ("sod", "Season of Discovery")
    FRESH = ("fresh", "Anniversary")
    ERA = ("era", "Era")


class Game(_LabeledEnum):
    RETAIL = ("retail", "retail", "Retail")
    PROGRESSION = ("classic-progression", "progression", "Progression")
    CLASSIC = ("classic", "classic", "Classic")
    FOREVER = ("forever", "forever", "Forever")

    def __init__(self, slug: str, code: str, label: str,
                 factions: frozenset[Faction] = frozenset(), variants: frozenset[Variant] = frozenset()):
        super().__init__(slug, code, label)
        self.factions = factions
        self.variants = variants


@dataclass(frozen = True, slots = True)
class Realm:
    game: Game
    region: Region
    name: str


@dataclass(frozen = True, slots = True)
class ClassicRealm(Realm):
    faction: Faction


@dataclass(frozen = True, slots = True)
class RulesetRealm(ClassicRealm):
    variant: Variant


_RealmDatabase = Mapping[Game, Mapping[Region, tuple[Realm, ...]]]


class RealmCatalog:
    _INIT_FLAG: str= "_initialized"
    _REALM_DIR: str = "data/realms"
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
        setattr(self, self._INIT_FLAG, True)
        self.realms: _RealmDatabase = self._load()

    def _create_realm_factory(self, columns: int) -> Callable[[Game, str, str, *str], Realm]:
        match columns:
            case 2:  # retail realm schema
                def factory(game: Game, reg: str, name: str, *_: str) -> Realm:
                    return Realm(game, self._parse_region(reg), name)
            case 3:  # classic realm schema
                def factory(game: Game, reg: str, name: str, *attributes: str) -> ClassicRealm:
                    return ClassicRealm(game, self._parse_region(reg), name, self._parse_faction(*attributes))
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
            raise RuntimeError(f"csv {game.code} is missing header row")
        bucket: defaultdict[Region, list[Realm]] = defaultdict(list)
        cb: Callable[[Game, str, str, *str], Realm] = self._create_realm_factory(len(reader.fieldnames))
        for row in reader:
            reg, name, *attributes = row.values()
            realm: Realm = cb(game, reg, name, *attributes)
            bucket[realm.region].append(realm)
        return { k: tuple(v) for k, v in bucket.items() }

    def _load(self) -> _RealmDatabase:
        buckets: Mapping[Game, Mapping[Region, tuple[Realm, ...]]] = dict()
        for game in Game:
            filename: str = self._CSV_NAME_FMT.format(game = game.code)
            path: Path = Project.resource_root() / self._REALM_DIR / filename
            with open(path, newline = "", encoding = FILE_ENCODING) as file:
                buckets[game] = self._parse_csv(game, CSVReader(file))
        return buckets

    @staticmethod
    def _parse_region(reg: str) -> Region:
        region: Optional[Region] = Region.reverse_map.get(reg)
        if region is None: raise RuntimeError(f"invalid region identifier: {reg}")
        return region

    @staticmethod
    def _parse_faction(fact: str) -> Faction:
        faction: Optional[Faction] = Faction.reverse_map.get(fact)
        if faction is None: raise RuntimeError(f"invalid faction identifier: {fact}")
        return faction

    @staticmethod
    def _parse_variant(var: str) -> Variant:
        variant: Optional[Variant] = Variant.reverse_map.get(var)
        if variant is None: raise RuntimeError(f"invalid faction identifier: {var}")
        return variant
