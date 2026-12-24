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

"""
The closed sets which classify a recipe: when it was introduced (Expansion), what it belongs to
(Profession, Specialization) and how it is obtained (RecipeSource).

Expansion and Profession are plain enums: they are chosen from a GUI, never decoded from API data.
Specialization and RecipeSource arrive in recipe data as numeric IDs, so they are ReverseEnums
(`Specialization.reverse_map.get(spec_id)`).
"""

from __future__ import annotations

from collections.abc import Iterator
from enum import Enum, auto
from functools import total_ordering, cached_property
from pathlib import Path
from typing import Final, Optional

from wow_recipe_calc.util.utils import ReverseEnum
from wow_recipe_calc.env.constants import WOWHEAD_BASE_URL
from wow_recipe_calc.env.project import Project


@total_ordering
class Expansion(Enum):
    CLASSIC = auto(), "World of Warcraft", "vanilla", "classic"
    BURNING_CRUSADE = auto(), "The Burning Crusade", "tbc", "tbc"
    WRATH = auto(), "Wrath of the Lich King", "wotlk", "wotlk"
    CATACLYSM = auto(), "Cataclysm", "cata", "cata"
    MISTS = auto(), "Mists of Pandaria", "mop", "mop-classic"
    WARLORDS = auto(), "Warlords of Draenor", "retail"
    LEGION = auto(), "Legion", "retail"
    BATTLE_FOR_AZEROTH = auto(), "Battle for Azeroth", "retail"
    SHADOWLANDS = auto(), "Shadowlands", "retail"
    DRAGONFLIGHT = auto(), "Dragonflight", "retail"
    WAR_WITHIN = auto(), "The War Within", "retail"
    MIDNIGHT = auto(), "Midnight", "retail"
    LAST_TITAN = auto(), "The Last Titan", "retail"

    def __init__(self, ordinal: int, label: str, navigation: str, portal: Optional[str] = None) -> None:
        self.__ordinal: int = ordinal
        self.__label: str = label
        self.__navigation: str = navigation
        self.__portal: Optional[str] = portal

    def ordinal(self) -> int:
        """
        :return: Order of the
        """
        return self.__ordinal

    @cached_property
    def url(self) -> str:
        """
        :return: WoWHead URL for the expansion
        """
        return urljoin(WOWHEAD_BASE_URL, f"{self.__portal}/" if self.__portal else str())

    @cached_property
    def path(self) -> Path:
        return Project.resource_root() / "data" / self.__navigation

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Expansion): return NotImplemented
        return self.__ordinal < other.__ordinal


class Profession(Enum):
    # label, resource, portal (entry point for requesting recipes), expansion introduced, secondary?
    ALCHEMY = ("Alchemy", "alchemy", "professions/alchemy", Expansion.CLASSIC)
    BLACKSMITHING = ("Blacksmithing", "blacksmithing", "professions/blacksmithing", Expansion.CLASSIC)
    COOKING = ("Cooking", "cooking", "secondary-skills/cooking", Expansion.CLASSIC, True)
    ENCHANTING = ("Enchanting", "enchanting", "professions/enchanting", Expansion.CLASSIC)
    ENGINEERING = ("Engineering", "engineering", "professions/engineering", Expansion.CLASSIC)
    INSCRIPTION = ("Inscription", "inscription", "professions/inscription", Expansion.WRATH)
    JEWELCRAFTING = ("Jewelcrafting", "jewelcrafting", "professions/jewelcrafting", Expansion.BURNING_CRUSADE)
    LEATHERWORKING = ("Leatherworking", "leatherworking", "professions/leatherworking", Expansion.CLASSIC)
    TAILORING = ("Tailoring", "tailoring", "professions/tailoring", Expansion.CLASSIC)

    def __init__(self, label: str, resource: str, portal: str, introduced: Expansion, secondary: bool = False) -> None:
        self.label: Final = label
        self.resource: Final = resource
        self.portal: Final = portal
        self.introduced: Final = introduced  # first expansion in which the profession existed
        self.secondary: Final = secondary  # secondary skills (e.g. Cooking) are learned alongside the two primaries

    @classmethod
    def available_in(cls, expansion: Expansion) -> Iterator[Profession]:
        """
        :param expansion: Expansion to query
        :return: Professions which existed in the expansion
        """
        return (p for p in cls if p.introduced <= expansion)


class Specialization(ReverseEnum):

    # ID notes: values are Wowhead spell IDs of the specialization. Wowhead page titles confirm 9787, 9788, 10660,
    # 20222 and 26801. The rest are marked "unverified": check them against your recipe data and remove the mark.
    ARMORSMITH = (9788, "Armorsmith", Profession.BLACKSMITHING, Expansion.CLASSIC)
    WEAPONSMITH = (9787, "Weaponsmith", Profession.BLACKSMITHING, Expansion.CLASSIC)
    GNOMISH_ENGINEER = (20219, "Gnomish Engineer", Profession.ENGINEERING, Expansion.CLASSIC)  # unverified
    GOBLIN_ENGINEER = (20222, "Goblin Engineer", Profession.ENGINEERING, Expansion.CLASSIC)
    DRAGONSCALE = (10656, "Dragonscale Leatherworking", Profession.LEATHERWORKING, Expansion.CLASSIC)  # unverified
    ELEMENTAL = (10658, "Elemental Leatherworking", Profession.LEATHERWORKING, Expansion.CLASSIC)  # unverified
    TRIBAL = (10660, "Tribal Leatherworking", Profession.LEATHERWORKING, Expansion.CLASSIC)
    MOONCLOTH = (26798, "Mooncloth Tailoring", Profession.TAILORING, Expansion.BURNING_CRUSADE)  # unverified
    SHADOWEAVE = (26801, "Shadoweave Tailoring", Profession.TAILORING, Expansion.BURNING_CRUSADE)
    SPELLFIRE = (26797, "Spellfire Tailoring", Profession.TAILORING, Expansion.BURNING_CRUSADE)  # unverified

    def __init__(self, spec_id: int, label: str, profession: Profession, introduced: Expansion) -> None:
        super().__init__(spec_id)
        self.label: Final = label
        self.profession: Final = profession
        self.introduced: Final = introduced  # expansion which introduced the specialization


class RecipeSource(ReverseEnum):
    """How a recipe is obtained, keyed by the source ID found in recipe data."""
    CRAFTED = (1, "Crafted")
    DROP = (2, "Drop")
    QUEST = (4, "Quest")
    VENDOR = (5, "Vendor")
    TRAINER = (6, "Trainer")
    FISHING = (16, "Fishing")
    PICKPOCKET = (21, "Pickpocket")

    def __init__(self, source_id: int, label: str) -> None:
        super().__init__(source_id)
        self.label: Final = label