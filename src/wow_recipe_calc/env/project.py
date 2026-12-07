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

import sys
import tomllib

from typing import Optional
from dataclasses import dataclass, fields
from functools import cache
from pathlib import Path

from platformdirs import PlatformDirs


@dataclass(frozen = True)
class ProjectMetadata:
    name: str
    version: str
    description: str
    authors: list[dict[str, str]]


class Project:
    def __new__(cls): raise TypeError("cannot instantiate abstract class")

    _TOML_LANDMARK: str = "pyproject.toml"
    _RES_ROOT_LANDMARKS: tuple[str, ...] = (  # files which are signs of the root folder
        _TOML_LANDMARK, "requirements.txt", "LICENSE", "setup.py", "setup.cfg", "poetry.lock")

    @classmethod
    @cache
    def metadata(cls) -> ProjectMetadata:
        """
        :return: Project metadata provided by .toml in the root directory
        """
        with (cls.resource_root() / cls._TOML_LANDMARK).open("rb") as file:  # read bytes
            metadata: Optional[dict] = tomllib.load(file).get("project", None)
        if not metadata: raise KeyError(f"[project] table missing from {cls._TOML_LANDMARK}")
        expected: set[str] = { field.name for field in fields(ProjectMetadata) }
        return ProjectMetadata(** {  # filter only fields we care about
            key: value for key, value in metadata.items() if key in expected
        })

    @classmethod
    @cache
    def resource_root(cls) -> Path:
        """
        :return: Path instance in which source directory root lives in
        """
        if getattr(sys, "frozen", False):  # check if program is being run from an exe
            return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        for parent in Path(__file__).resolve().parents:
            if any((parent / lm).exists() for lm in cls._RES_ROOT_LANDMARKS):
                return parent  # folder is almost certainly the project root
        raise FileNotFoundError("project root could not be found")

    @classmethod
    @cache
    def storage_root(cls) -> Path:
        """
        :return: Path instance in which holds persistent mutable storage for the application
        """
        path: Path = PlatformDirs(cls.name(), appauthor = False).user_data_path  # param avoids nested folders
        path.mkdir(parents = True, exist_ok = True)
        return path

    @classmethod
    @cache
    def cache_root(cls) -> Path:
        """
        :return: Path instance in which holds temporary mutable storage for the application
        """
        path: Path = PlatformDirs(cls.name(), appauthor = False).user_cache_path  # param avoids nested folders
        path.mkdir(parents = True, exist_ok = True)
        return path

    @classmethod
    def name(cls) -> str:
        """
        :return: Name of the project
        """
        return cls.metadata().name

    @classmethod
    @cache
    def version(cls) -> tuple[tuple[int, ...], str]:
        """
        :return: Current semantic versioning of the project, by parts & full
        """
        version: str = cls.metadata().version
        return tuple(map(int, version.split("."))), version

    @classmethod
    def authors(cls) -> list[dict[str, str]]:
        """
        :return: List of author information
        """
        return cls.metadata().authors
