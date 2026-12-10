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

from os import replace as replace_file
from logging import Logger, getLogger
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

logger: Logger = getLogger(__name__)

type Key = tuple[str, ...]


@dataclass(frozen = True, slots = True)
class CacheEntry:
    path: Path
    timestamp: int  # unix timestamp


class CacheStore:
    _FILENAME_SEP: str = "."
    _CACHE_FILE_EXT: str = ".csv"
    _TEMP_FILE_EXT: str = ".tmp"

    def __init__(self, directory: Path) -> None:
        """
        :param directory: Directory path in which this cache manages
        """
        self.__dir_path: Path = directory
        self.__dir_path.mkdir(parents = True, exist_ok = True)

    def get(self, key: Key) -> Optional[CacheEntry]:
        """
        :param key: Key to be used to locate the cached pricing data
        :return: Cached data, if it exists
        """
        prefix: str = self._make_file_stem(key)
        # Find the cached pricing data for the key, if it exists
        path: Optional[Path] = next(self.__dir_path.glob(f"{prefix}.*{self._CACHE_FILE_EXT}"), None)
        if path is None: return None
        timestamp: int = int(path.stem.rpartition(self._FILENAME_SEP)[2])
        return CacheEntry(path, timestamp)

    def save(self, key: Key, data: bytes, timestamp: int) -> Optional[CacheEntry]:
        """
        :param key: Stubs used to identify the cached data
        :param data: File data in byte-form
        :param timestamp: Timestamp the data was requested
        :return: Data, if successfully cached
        """
        k: str = self._make_file_stem(key)
        tmp_path: Path = self.__dir_path / f"{k}{self._FILENAME_SEP}{timestamp}{self._TEMP_FILE_EXT}"
        try:
            tmp_path.write_bytes(data)
        except OSError:
            logger.exception("Failed to write temporary cache file: %s", tmp_path)
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            return None

        move_path: Path = tmp_path.with_suffix(self._CACHE_FILE_EXT)
        try:
            replace_file(tmp_path, move_path)
        except OSError:
            logger.exception("Failed to replace cache file: %s", move_path)
            return CacheEntry(tmp_path, timestamp)
        return CacheEntry(move_path, timestamp)

    @staticmethod
    def discard(entry: CacheEntry) -> None:
        """
        :param entry: Cached entry to be discarded
        """
        try:
            entry.path.unlink(missing_ok = True)
        except OSError:
            logger.warning("could not remove cached file: %s", entry.path)

    def _make_file_stem(self, key: Key) -> str:  # translates components into a file stem
        return self._FILENAME_SEP.join(key)
