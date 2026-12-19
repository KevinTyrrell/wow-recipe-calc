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

from time import time
from datetime import datetime, timezone
from typing import NamedTuple, Mapping, Self, Any, ClassVar, Mapping
from types import MappingProxyType as FrozenDict
from enum import Enum, EnumType

def unix_ts() -> int:
    """
    :return: Current unix timestamp
    """
    return int(time())

def parse_utc_timestamp(ts: str) -> datetime:
    """
    :param ts: ISO 8601 UTC timestamp to be parsed
    :return: Datetime instance
    """
    dt: datetime = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo = timezone.utc)  # defaults to UTC
    return dt.astimezone(timezone.utc)


class _ReverseEnumType(EnumType):
    _REVERSE_MAP: ClassVar[str] = "reverse_map"

    def __new__(metacls, name: str, bases: tuple[type, ...],
                namespace: Any, **kwargs: Any) -> Any:
        cls: _ReverseEnumType = super().__new__(metacls, name, bases, namespace, **kwargs)
        reverse_map: FrozenDict[str, ReverseEnum] = FrozenDict({member.key: member for member in cls})
        type.__setattr__(cls, metacls._REVERSE_MAP, reverse_map)  # definition
        return cls

    def __setattr__(cls, name: str, value: object) -> None:
        if name == _ReverseEnumType._REVERSE_MAP and name in cls.__dict__:
            raise AttributeError(f"{_ReverseEnumType._REVERSE_MAP} cannot be reassigned")  # reject mutations
        super().__setattr__(name, value)


class ReverseEnum(Enum, metaclass = _ReverseEnumType):
    reverse_map: ClassVar[Mapping[str, Self]]  # declaration

    def __init__(self, key: str) -> None:
        """
        :param key: Unique key, used to retrieve the enum instance
        """
        self.__key: str = key

    @property
    def key(self) -> str:
        """
        :return: Unique key, used to retrieve the enum instance
        """
        return self.__key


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
