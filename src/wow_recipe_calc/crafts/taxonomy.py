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

from collections.abc import Iterator
from enum import auto
from functools import total_ordering, cached_property
from pathlib import Path
from typing import Final, Optional

from wow_recipe_calc.util.enum_utils import LabelReverseEnum, LabelEnum
from wow_recipe_calc.env.constants import WOWHEAD_BASE_URL
from wow_recipe_calc.env.project import Project
from wow_recipe_calc.env.constants import RECIPE_DIR_NAV


@total_ordering
class Expansion(LabelEnum):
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
        super().__init__(label)
        self.__ordinal: int = ordinal
        self.__navigation: str = navigation
        self.__portal: Optional[str] = portal

    def ordinal(self) -> int:
        """
        :return: Ordinal of the expansion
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
        return Project.resource_root() / RECIPE_DIR_NAV / self.__navigation

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Expansion): return NotImplemented
        return self.__ordinal < other.__ordinal


class Profession(LabelEnum):
    ALCHEMY = ("Alchemy", "alchemy")
    BLACKSMITHING = ("Blacksmithing", "blacksmithing")
    COOKING = ("Cooking", "cooking")
    ENCHANTING = ("Enchanting", "enchanting")
    ENGINEERING = ("Engineering", "engineering")
    INSCRIPTION = ("Inscription", "inscription", Expansion.WRATH)
    JEWELCRAFTING = ("Jewelcrafting", "jewelcrafting", Expansion.BURNING_CRUSADE)
    LEATHERWORKING = ("Leatherworking", "leatherworking")
    TAILORING = ("Tailoring", "tailoring")

    def __init__(self, label: str, resource: str, introduced: Expansion = Expansion.CLASSIC) -> None:
        super().__init__(label)
        self.__resource: str = resource
        self.__introduced: Expansion = introduced

    @cached_property
    def portal(self) -> str:
        """
        :return: WH navigation portal corresponding to the profession
        """
        if self.secondary: return f"secondary-skills/{self.__resource}"
        return f"professions/{self.__resource}"

    @property
    def secondary(self) -> bool:
        """
        :return: True if this profession is a secondary skill
        """
        return self == Profession.COOKING  # no point in supporting bandaging

    @property
    def introduced(self) -> Expansion:
        """
        :return: Expansion when the profession was first introduced
        """
        return self.introduced

    @classmethod
    def availability(cls, expansion: Expansion) -> Iterator[Profession]:
        """
        :param expansion: Expansion to query
        :return: Professions which existed in the expansion
        """
        return (p for p in cls if p.introduced <= expansion)


class Specialization(LabelReverseEnum):
    ARMORSMITH = (9788, "Armorsmith", Profession.BLACKSMITHING)
    WEAPONSMITH = (9787, "Weaponsmith", Profession.BLACKSMITHING)
    GNOMISH_ENGINEER = (20219, "Gnomish Engineer", Profession.ENGINEERING)  # unverified
    GOBLIN_ENGINEER = (20222, "Goblin Engineer", Profession.ENGINEERING)
    DRAGONSCALE = (10656, "Dragonscale Leatherworking", Profession.LEATHERWORKING)  # unverified
    ELEMENTAL = (10658, "Elemental Leatherworking", Profession.LEATHERWORKING)  # unverified
    TRIBAL = (10660, "Tribal Leatherworking", Profession.LEATHERWORKING)
    MOONCLOTH = (26798, "Mooncloth Tailoring", Profession.TAILORING, Expansion.BURNING_CRUSADE)  # unverified
    SHADOWEAVE = (26801, "Shadoweave Tailoring", Profession.TAILORING, Expansion.BURNING_CRUSADE)
    SPELLFIRE = (26797, "Spellfire Tailoring", Profession.TAILORING, Expansion.BURNING_CRUSADE)  # unverified

    def __init__(self, spec_id: int, label: str,
                 profession: Profession, introduced: Expansion = Expansion.CLASSIC) -> None:
        super().__init__(spec_id, label)
        self.__profession: Profession = profession
        self.__introduced: Expansion = introduced

    @property
    def profession(self) -> Profession:
        """
        :return: Profession which the specialization belongs to
        """
        return self.__profession

    @property
    def introduced(self) -> Expansion:
        """
        :return: Expansion when the specialization was first introduced
        """
        return self.__introduced

    @classmethod
    def availability(cls, expansion: Expansion, profession: Profession) -> Iterator[Specialization]:
        """
        :param expansion: Expansion to query
        :param profession: Profession to query
        :return: Specializations which existed in the expansion for the profession
        """
        return (p for p in cls if (profession is p.profession and expansion <= p.introduced))


class RecipeSource(LabelReverseEnum):
    CRAFTED = (1, "Crafted")
    DROP = (2, "Drop")
    QUEST = (4, "Quest")
    VENDOR = (5, "Vendor")
    TRAINER = (6, "Trainer")
    FISHING = (16, "Fishing")
    PICKPOCKET = (21, "Pickpocket")
