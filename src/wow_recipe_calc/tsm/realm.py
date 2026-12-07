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

from dataclasses import dataclass
from typing import TypeVar, Optional, Any, Self, Mapping
from enum import Enum, EnumMeta, _EnumDict
from threading import Lock as Mutex
from csv import reader as CSVReader
from collections import defaultdict

from wow_recipe_calc.env.project import Project


class _LabeledEnum(Enum):
    reverse_map: Mapping[str, Self]

    def __init__(self, code: str, label: str) -> None:
        self.code = code
        self.label = label

    def __init_subclass__(cls, **kwargs: Any) -> None:  # allow enum lookup by code
        super().__init_subclass__(**kwargs)
        cls.reverse_map = { member.code: member for member in cls }


class Region(_LabeledEnum):
    KR = ("KR", "Korea")
    TW = ("TW", "Taiwan")
    US = ("US", "United States")
    EU = ("EU", "Europe")


class Game(_LabeledEnum):
    RETAIL = ("retail", "Retail")
    PROGRESSION = ("progression", "Progression")
    CLASSIC = ("classic", "Classic")
    FOREVER = ("forever", "Forever")


class Faction(_LabeledEnum):
    HORDE = ("horde", "Horde")
    ALLIANCE = ("alliance", "Alliance")


class Variant(_LabeledEnum):
    HC = ("hc", "Hardcore")
    SOD = ("sod", "Season of Discovery")
    FRESH = ("fresh", "Fresh")

_TGameModeMeta = TypeVar("_TGameModeMeta", bound = "_GameModeMeta")


class _GameModeMeta(EnumMeta):
    def __new__(mcs: type[_TGameModeMeta], cls_name: str, bases: tuple[type, ...],
                classdict: _EnumDict, **kwargs: Any) -> _TGameModeMeta:
        cls: _TGameModeMeta = super().__new__(mcs, cls_name, bases, classdict, **kwargs)
        if bases:  # Create the reverse map once the class has finished loading elements
            cls._by_game = { mode.game: mode for mode in cls }  # type: ignore[attr-defined]
        return cls


class _GameMode(Enum, metaclass = _GameModeMeta):
    RETAIL = Game.RETAIL
    PROGRESSION = (Game.PROGRESSION, frozenset(Faction))
    CLASSIC = (Game.CLASSIC, frozenset(Faction), frozenset(Variant))
    FOREVER = (Game.FOREVER, frozenset(Faction))

    _by_game: dict[Game, _GameMode]  # reverse map, defined in metaclass

    def __init__(self, game: Game,
                 factions: frozenset[Faction] = frozenset(), variants: frozenset[Variant] = frozenset()) -> None:
        self.game: Game = game
        self.factions: frozenset[Faction] = factions
        self.variants: frozenset[Variant] = variants

    @classmethod
    def from_game(cls, game: Game) -> _GameMode:
        try:
            return cls._by_game[game]
        except KeyError as err:
            raise ValueError(f"unsupported game instance: {game}") from err


@dataclass(frozen = True, slots = True)
class Realm:
    name: str
    region: Region
    game: Game
    faction: Optional[Faction] = None
    variant: Optional[Variant] = None

_RealmDatabase = Mapping[Game, Mapping[Region, tuple[Realm, ...]]]


class RealmCatalog:
    _INIT_FLAG: str = "_initialized"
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
        self.realms: _RealmDatabase = self.__load()

    @staticmethod
    def _parse_region(reg: str) -> Region:
        region: Optional[Region] = Region.reverse_map.get(reg)
        if region is None: raise ValueError(f"invalid region name: {reg}")
        return region

    @staticmethod
    def _parse_faction(name: str) -> tuple[str, Optional[Faction]]:
        for faction in Faction:
            prefix: str = name.removesuffix(f" - {faction.label}")
            if len(prefix) != len(name):
                return prefix, faction
        return name, None

    @classmethod
    def _parse_row(cls, mode: _GameMode, reg: str, name: str) -> Realm:
        region: Region = cls._parse_region(reg)
        if mode.factions:
            name, faction = cls._parse_faction(name)
            return Realm(name, region, mode.game, faction)
        return Realm(name, region, mode.game)

    @classmethod
    def _iterate_rows(cls, mode: _GameMode) -> Iterator[Realm]:
        filename: str = cls._CSV_NAME_FMT.format(game = mode.game.label)
        path: Path = Project.resource_root() / cls._REALM_DIR / filename
        with open(path, "r") as csv_file:
            reader: Iterator[list[str]] = CSVReader(csv_file); next(reader)  # consume header
            for raw_region, raw_name in reader:
                yield cls._parse_row(mode, raw_region, raw_name)

    def __load(self) -> _RealmDatabase:
        build: defaultdict[Game, defaultdict[Region, list[Realm]]] = (
            defaultdict(lambda: defaultdict(list)))
        for mode in _GameMode:
            bucket: defaultdict[Region, list[Realm]] = build[mode.game]
            for realm in self._iterate_rows(mode):
                bucket[realm.region].append(realm)
        return {
            game: {
                region: tuple(sorted(realms, key = lambda r: r.name))
                for region, realms in regions.items()
            }
            for game, regions in build.items()
        }
