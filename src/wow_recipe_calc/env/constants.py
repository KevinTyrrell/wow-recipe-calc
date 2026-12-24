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

from typing import Final

# File IO
FILE_ENCODING: Final[str] = "utf-8"

DATA_DIR_NAV: Final[str]  = "data"
REALM_DIR_NAV: Final[str]  = f"{DATA_DIR_NAV}/realms"
ITEM_DIR_NAV: Final[str]  = f"{DATA_DIR_NAV}/items"
RECIPE_DIR_NAV: Final[str]  = f"{DATA_DIR_NAV}/recipes"

# Web Requests
WOWHEAD_BASE_URL: Final[str]  = "https://www.wowhead.com/"
