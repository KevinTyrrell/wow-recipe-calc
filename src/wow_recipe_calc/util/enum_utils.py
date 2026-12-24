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

from enum import EnumType, Enum
from typing import Self, Any, ClassVar, Mapping, Hashable
from types import MappingProxyType as FrozenDict


class _ReverseEnumType(EnumType):
    _REVERSE_MAP_KEY: ClassVar[str] = "reverse_map"

    def __new__(metacls, name: str, bases: tuple[type, ...], namespace: Any, **kwargs: Any) -> Any:
        cls: _ReverseEnumType = super().__new__(metacls, name, bases, namespace, **kwargs)
        # Skip building the map on the abstract base class itself if it has no members
        reverse_map: FrozenDict[Any, ReverseEnum] = FrozenDict({member.key: member for member in cls})
        if len(reverse_map) != len(cls):
            raise ValueError(f"{name}: reverse-map key:value pairs are not one-to-one")
        type.__setattr__(cls, metacls._REVERSE_MAP_KEY, reverse_map)
        return cls

    def __setattr__(cls, name: str, value: object) -> None:
        if name == cls._REVERSE_MAP_KEY and name in cls.__dict__:
            raise AttributeError(f"{cls._REVERSE_MAP_KEY} cannot be reassigned")
        super().__setattr__(name, value)


class ReverseEnum(Enum, metaclass = _ReverseEnumType):
    reverse_map: ClassVar[Mapping[Any, Self]]

    def __init__(self, key: Hashable) -> None:
        """
        :param key: Unique hashable key used to retrieve the enum instance
        """
        self.__key: Hashable = key

    @property
    def key(self) -> _ReverseKey:
        """
        :return: Unique key used to retrieve the enum instance
        """
        return self.__key


class LabelEnum(Enum):
    def __init__(self, label: str) -> None:
        """
        :param label: Label representing the enum instance
        """
        self.__label: str = label

    @property
    def label(self) -> str:
        """
        :return: Label representing the enum instance
        """
        return self.__label

    def __str__(self) -> str: return self.__label

class LabelReverseEnum(ReverseEnum, LabelEnum):
    def __init__(self, key: Hashable, label: Optional[str] = None) -> None:
        """
        :param key: Unique hashable key used to retrieve the enum instance
        :param label: Label representing the enum instance, default: key
        """
        ReverseEnum.__init__(self, key)
        LabelEnum.__init__(self, str(key if label is None else label))
