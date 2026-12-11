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
import csv

from shutil import rmtree
from io import StringIO

from wow_recipe_calc.tsm.realm import *
from wow_recipe_calc.tsm.tsm_client import *
from wow_recipe_calc.util.utils import CurrencyCoins


class TestResources(unittest.TestCase):
    def test_toml(self) -> None:
        self.assertEqual("wow-recipe-calc", Project.name())
        self.assertLessEqual((2, 0, 0), *Project.version())
        self.assertEqual("Kevin Tyrrell", next(iter(Project.authors()[0].values())))

    def test_project_paths(self) -> None:
        self.assertTrue((Project.resource_root() / "README.md").is_file())
        self.assertTrue(Project.cache_root().is_dir())
        self.assertTrue(Project.storage_root().is_dir())

    def test_realm_data(self) -> None:
        realm_stubs: tuple[str, ...] = ("progression", "classic", "forever", "retail")
        for realm in realm_stubs:
            filename: str = f"realm-names-{realm}.csv"
            p: Path = Project.resource_root() / "data/realms" / filename
            self.assertTrue(p.is_file())
            d: list[dict[str, str]] = self._read_csv(p)
            self.assertLess(0, len(d))
            self.assertIn("name", d[0])

    def test_reversible(self) -> None:
        self.assertEqual(Variant.FRESH, Variant.reverse_map["Anniversary"])
        self.assertEqual(Faction.HORDE, Faction.reverse_map["Horde"])
        self.assertEqual(Region.EU, Region.reverse_map["EU"])

    def test_realm_load(self) -> None:
        catalog: RealmCatalog = RealmCatalog()
        self.assertEqual(4, len(catalog.realms))

    @staticmethod
    def _read_csv(path: Path) -> list[dict[str, str]]:
        with open(path, newline = "", encoding = "utf-8") as file:
            return list(CSVReader(file))

class TestCache(unittest.TestCase):
    def setUp(self) -> None:
        self.dir_path: Path = Project.cache_root() / "TestCache"
        self.cache: CacheStore = CacheStore(self.dir_path)
        self.ts: int = unix_ts()
        self.realm: Realm = RulesetRealm(
            Game.CLASSIC, Region.US, "Nightslayer", Faction.ALLIANCE, Variant.FRESH)

    def tearDown(self) -> None:
        if self.dir_path.exists():
            rmtree(self.dir_path)

    @staticmethod
    def make_csv() -> bytes:
        buffer: StringIO = StringIO()
        writer: csv.Writer = csv.writer(buffer)
        writer.writerows([
            ["items", "ids", "counts"],
            ["Iron Ore", "23313", "5"],
        ])
        return buffer.getvalue().encode(FILE_ENCODING)

    def test_cache_1(self) -> None:
        slugs: tuple[str, ...] = self.realm.slugify()
        self.assertIsNone(self.cache.get(slugs))
        e: Optional[CacheEntry] = self.cache.save(slugs, self.make_csv(), self.ts)
        self.assertIsNotNone(e)
        self.assertEqual(e, self.cache.get(slugs))
        e: CacheEntry  # linter
        self.cache.discard(e)

    def test_request_1(self) -> None:
        client: TSMClient = TSMClient(self.dir_path)
        pricing: PriceData = client.load(self.realm)
        price: Optional[ItemPrice] = pricing.get(21884)  # Primal Fire
        self.assertIsNotNone(price)
        self.assertEqual(price, pricing.get_by_name("Primal Fire"))
        self.assertLess(100000, price.market_value)
        self.assertLess(10, CurrencyCoins.by_copper(price.market_value)[0])

if __name__ == '__main__':
    unittest.main()
