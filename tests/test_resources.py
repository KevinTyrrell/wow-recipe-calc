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
from wow_recipe_calc.util.container.json_wrapper import *
from wow_recipe_calc.crafts.item_db import *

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
        realm_stubs: tuple[str, ...] = ("classic-progression", "classic", "forever", "retail")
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


class TestEditJSON(unittest.TestCase):
    def test_edit_json_1(self) -> None:
        self.wrapper["apples"] = 5
        self.assertIn("apples", self.wrapper)
        self.assertEqual(1, len(self.wrapper))
        self.wrapper.update({ "pears": 2 })
        self.assertIn("pears", self.wrapper)
        self.assertEqual(2, len(self.wrapper))
        self.assertEqual(2, self.wrapper["pears"])
        self.assertEqual(2, self.wrapper.pears)
        self.assertRaises(KeyError, lambda: self.wrapper["melon"])
        self.assertDictEqual({ "apples": 5, "pears": 2 }, dict(self.wrapper))

    def test_edit_nested_json(self) -> None:
        student: dict[str, Any] = {
            "age": 5,
            "enrollment": {
                "CS151": {
                    "name": "Object Oriented Programming",
                    "grades": {
                        "avg": 79.2,
                        "lowest": 21.9,
                        "count": 20
                    }
                }
            }
        }
        self.wrapper.update(student)
        self.assertIn("age", self.wrapper)
        self.assertEqual(20, self.wrapper.enrollment.CS151.grades.count)
        self.assertLessEqual(120, sum(self.wrapper.enrollment.CS151.grades.values()))
        counter: int = 0
        for k, v in self.wrapper.enrollment.CS151.grades.items():
            if len(k) >= 3 and v >= 20: counter += 1
        self.assertEqual(3, counter)

    def test_save_load_json_1(self) -> None:
        sample: dict[str, str] = {
            "username": "alex",
            "password": "block934",
        }
        self.wrapper.update(sample)
        self.wrapper.save()
        wrapper: ReadOnlyDictFile = read_json(self.jso_path, dict)
        self.assertTrue(isinstance(wrapper, ReadOnlyDictFile))
        def mutate(x: ReadOnlyDictFile) -> None:
            x["causes exception"] = True
        self.assertRaises(TypeError, mutate, wrapper)
        self.assertIs(wrapper, wrapper.readonly)
        wrapper.load()
        self.assertDictEqual(sample, dict(wrapper))
        self.assertEqual(str(sample), str(wrapper))

    def test_save_load_json_2(self) -> None:
        self.assertRaises(IOError, self.wrapper.load)
        def mutate(x: MutableDictFile) -> None:
            x.save = dict()
        self.assertRaises(AttributeError, mutate, self.wrapper)

    def test_edit_json_3(self) -> None:
        wrapper: MutableListFile = edit_json(self.jso_path, list)
        wrapper.append(8)
        wrapper.append(6)
        wrapper.extend([7, 5, 3, 0, 9])
        wrapper.save()
        wrapper = edit_json(self.jso_path, list)
        wrapper.load()
        self.assertListEqual([8, 6, 7, 5, 3, 0, 9], list(wrapper))

    def setUp(self) -> None:
        self.jso_path: Path = Project.cache_root() / "TestEditJSON.json"
        self.wrapper: MutableDictFile = MutableDictFile(self.jso_path)

    def tearDown(self) -> None:
        self.jso_path.unlink(missing_ok = True)


class TestItemDB(unittest.TestCase):
    class FailToFind(ItemNameSource):
        def get_item_name(self, item_id: int) -> Optional[str]:
            return None


    def setUp(self) -> None:
        self.path: Path = Project.resource_root() / "data/items/item_db.json"
        self.db: ItemDB = ItemDB(self.path, self.FailToFind())

    def test_item_db_1(self) -> None:
        self.assertIsNotNone(self.db.item(818))  # Tigerseye
        self.assertIsNotNone(self.db.item(3864))  # Citrine
        self.assertRaises(LookupError, lambda: self.db.id("Does Not Exist"))
        self.assertRaises(LookupError, lambda: self.db.name(0))
        self.assertEqual("malachite", self.db.name(774))
        self.assertEqual("Tigerseye", self.db.formal(818))
        self.assertEqual(1529, self.db.id("jade"))


if __name__ == '__main__':
    unittest.main()
