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

from dataclasses import dataclass
from typing import Mapping, Optional, Any
from types import MappingProxyType as ReadOnlyMap
from logging import getLogger, Logger

from wow_recipe_calc.crafts.item_db import ItemDB, Item
from wow_recipe_calc.util.container.json_wrapper import ReadOnlyDict, MISSING, ReadOnlyList
from wow_recipe_calc.util.utils import ReverseEnum

logger: Logger = getLogger(__name__)


class _RecipeSchema:
    NAME = "name"
    LEARNED = "learned"
    YELLOW = "yellow"
    GRAY = "gray"
    REAGENTS = "reagents"
    PRODUCT = "product"
    PRODUCES = "produces"
    SOURCES = "sources"
    SPECIALIZATION = "specialization"


class RecipeSource(ReverseEnum):
    CRAFTED = (1, "Crafted")
    DROP = (2, "Drop")
    QUEST = (4, "Quest")
    VENDOR = (5, "Vendor")
    TRAINER = (6, "Trainer")
    FISHING = (16, "Fishing")
    PICKPOCKET = (21, "Pickpocket")

    def __init__(self, source_id: int, label: str) -> None:
        super().__init__(source_id)
        self.__label: str = label

    @property
    def label(self) -> str:
        """
        :return: Formal label of the recipe source
        """
        return self.__label


class RecipeSpecialization(ReverseEnum):
    ...


class RecipeParser:
    def __init__(self, raw: ReadOnlyDict, item_db: ItemDB) -> None:
        """
        :param raw: Raw JSON object of the recipe
        :param item_db: Item database reference
        """
        self.__raw: ReadOnlyDict = raw
        self.__item_db: ItemDB = item_db

    @property
    def name(self) -> str:
        value: str = self._required_param(_RecipeSchema.NAME)
        if not (value := value.strip()):
            raise ValueError(f"recipe name must not be empty: {self.__raw.python_repr()}")
        return value

    @property
    def product(self) -> Item:
        value: int = self._required_param(_RecipeSchema.PRODUCT)
        return self._retrieve_item(value)

    @property
    def reagents(self) -> Mapping[Item, int]:
        reagents: ReadOnlyList = self._required_param(_RecipeSchema.REAGENTS)
        if not reagents:
            raise ValueError(f"recipe reagents cannot be empty, json: {self.__raw.python_repr()}")
        materials: dict[Item, int] = dict()
        for item_id, qty in reagents:
            if qty <= 0: raise ValueError(f"recipe reagent must be positive: "
                                          f"({item_id}, {qty}), json: {self.__raw.python_repr()}")
            materials[self._retrieve_item(item_id)] = qty
        return ReadOnlyMap(materials)

    @property
    def produces(self) -> float:
        produces: float = self._required_param(_RecipeSchema.PRODUCES)
        if produces <= 1:
            raise ValueError(f"recipe produce yield must be at least 1: {produces}, json: {self.__raw.python_repr()}")
        return float(produces)

    @property
    def sources(self) -> frozenset[RecipeSource]:
        sources: ReadOnlyList = self._required_param(_RecipeSchema.SOURCES)
        if not sources:
            raise ValueError(f"recipe sources cannot be empty, json: {self.__raw.python_repr()}")
        unique: set[RecipeSource] = set()
        for source_id in sources:
            source: Optional[RecipeSource] = RecipeSource.reverse_map.get(source_id)
            if source is None:
                raise ValueError(f"recipe source unknown: {source_id}, json: {self.__raw.python_repr()}")
            if source in unique:
                logger.warning("duplicate recipe source: %d, json: %s", source_id, self.__raw.python_repr())
            unique.add(source)
        return frozenset(unique)

    @property
    def specialization(self) -> Optional[Specialization]:
        try: text: Optional[str] = self.__raw.specialization
        except AttributeError: return None  # key absent
        return None if text is None else Specialization.from_str(text)

    def _item(self, item_id: int) -> Item:
        if item_id <= 0: raise ValueError(f"item ID must be positive, received: {item_id}")  # never ask the server
        return self.__items[item_id]

    def _retrieve_item(self, item_id: int) -> Item:
        item: Optional[Item] = self.__item_db.item(item_id)
        if item is None:
            raise ValueError(f"recipe item could not be resolved: {item_id}, json: {self.__raw.python_repr()}")
        return item

    def _required_param(self, key: str) -> Any:
        value: Any = self.__raw.get(key)
        if value == MISSING:
            raise ValueError(f"required recipe attribute was missing: {key}, json: {self.__raw.python_repr()}")
        return value
