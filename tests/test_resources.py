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

from wow_recipe_calc.env.project import Project


class TestResources(unittest.TestCase):
    def test_toml(self) -> None:
        self.assertEqual("wow-recipe-calc", Project.name())
        self.assertLessEqual((2, 0, 0), *Project.version())
        self.assertEqual("Kevin Tyrrell", next(iter(Project.authors()[0].values())))

    def test_project_paths(self) -> None:
        self.assertTrue((Project.resource_root() / "README.md").is_file())
        self.assertTrue(Project.cache_root().is_dir())
        self.assertTrue(Project.storage_root().is_dir())


if __name__ == '__main__':
    unittest.main()
