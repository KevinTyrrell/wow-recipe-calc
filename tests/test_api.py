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

import unittest

from wow_recipe_calc.tsm.realm import *
from wow_recipe_calc.tsm.realm import _GameMode


class TestRealms(unittest.TestCase):
    def test_realm_structure(self) -> None:
        for game, wrapped in zip(Game, _GameMode):
            self.assertEqual(wrapped, _GameMode.from_game(game))


if __name__ == '__main__':
    unittest.main()
