"""Unit tests for the pure helpers in scripts/ (no game files needed).

Run: python -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import tcc_check  # noqa: E402
import tcc_coach  # noqa: E402
import tcc_export  # noqa: E402
import tcc_market_views  # noqa: E402


class LuaWriter(unittest.TestCase):
    """tcc_coach.lua writes the plan that the addon loads as Tasks.lua."""

    def test_scalars(self):
        self.assertEqual(tcc_coach.lua(True), "true")
        self.assertEqual(tcc_coach.lua(False), "false")
        self.assertEqual(tcc_coach.lua(9500), "9500")
        self.assertEqual(tcc_coach.lua(9500.0), "9500")
        self.assertEqual(tcc_coach.lua(12.5), "12.5")

    def test_strings_are_escaped_for_lua(self):
        self.assertEqual(tcc_coach.lua('say "hi"'), '"say \\"hi\\""')
        self.assertEqual(tcc_coach.lua("a\\b"), '"a\\\\b"')
        self.assertEqual(tcc_coach.lua("two\nlines"), '"two lines"')

    def test_tables(self):
        self.assertEqual(tcc_coach.lua([]), "{}")
        self.assertEqual(tcc_coach.lua(["Buy", "Sell"]), '{ "Buy", "Sell" }')
        self.assertEqual(tcc_coach.lua({"id": "s-1", "qty": 2}), '{ id = "s-1", qty = 2 }')
        nested = tcc_coach.lua({"tasks": [{"id": "t-1"}]})
        self.assertIn('id = "t-1"', nested)
        self.assertTrue(nested.startswith("{\n"))

    def test_unsupported_type_is_an_error(self):
        with self.assertRaises(TypeError):
            tcc_coach.lua(object())

    def test_task_ids_are_stable(self):
        """Ticks stay attached to a task across checks only if its id never changes."""
        self.assertEqual(tcc_coach.tid("buy", "Rosin", 5), tcc_coach.tid("buy", "Rosin", 5))
        self.assertNotEqual(tcc_coach.tid("buy", "Rosin", 5), tcc_coach.tid("buy", "Rosin", 6))
        self.assertRegex(tcc_coach.tid("x"), r"^a-[0-9a-f]{8}$")

    def test_gold_formatting(self):
        self.assertEqual(tcc_coach.n(12345.6), "12,346")


class SavedVariablesReader(unittest.TestCase):
    """tcc_export.lua_to_obj reads the tables ESO writes to SavedVariables."""

    def test_reads_saved_variables_table(self):
        text = '''CoachClaude_SV =
{
    ["Default"] =
    {
        ["state"] =
        {
            ["s-1"] = { ["s"] = "done", ["qty"] = 2, },
        },
        [1] = 3.5,
    },
}'''
        obj = tcc_export.lua_to_obj(text)
        self.assertEqual(obj["Default"]["state"]["s-1"], {"s": "done", "qty": 2})
        self.assertEqual(obj["Default"]["1"], 3.5)

    def test_escaped_quotes_in_keys(self):
        obj = tcc_export.lua_to_obj('x = { ["a \\"b\\""] = 1, }')
        self.assertEqual(obj['a "b"'], 1)


class MarketHelpers(unittest.TestCase):
    def test_guild_label_restores_spaces(self):
        self.assertEqual(tcc_export.guild_label("TheCozyGoblins"), "The Cozy Goblins")
        self.assertEqual(tcc_export.guild_label("Daggerfall Traders"), "Daggerfall Traders")
        self.assertEqual(tcc_export.guild_label("ESOUI"), "ESOUI")

    def test_megaserver_site(self):
        self.assertEqual(tcc_export.ttc_site("NA"), "https://us.tamrieltradecentre.com")
        self.assertEqual(tcc_export.ttc_site("EU"), "https://eu.tamrieltradecentre.com")

    def test_market_fields_prefer_sale_average(self):
        f = tcc_export.mkt_fields({"SA": 1234.567, "A": 2000, "SE": 40, "S": 1300, "N": 900, "EC": 12})
        self.assertEqual(f["market_avg_sale"], 1234.57)
        self.assertEqual(f["market_sales_count"], 40)
        self.assertEqual(f["market_min_listing"], 900)

    def test_market_fields_fall_back_to_listing_average(self):
        self.assertEqual(tcc_export.mkt_fields({"A": 500})["market_avg_sale"], 500)

    def test_market_fields_with_no_data(self):
        self.assertEqual(set(tcc_export.mkt_fields(None).values()), {""})

    def test_price_rounding_by_size(self):
        self.assertEqual(tcc_check._round_price(12340), 12350)  # 1,000+: nearest 50
        self.assertEqual(tcc_check._round_price(237), 235)      # 100+: nearest 5
        self.assertEqual(tcc_check._round_price(42.4), 42)      # under 100: whole gold
        self.assertEqual(tcc_check._round_price(0.2), 1)        # never below 1

    def test_number_parsing(self):
        self.assertEqual(tcc_market_views.num("12.5"), 12.5)
        self.assertIsNone(tcc_market_views.num(""))
        self.assertIsNone(tcc_market_views.num(None))

    def test_age_formatting(self):
        self.assertEqual(tcc_market_views.fmt_age(None), "")
        self.assertEqual(tcc_market_views.fmt_age(0.5), "12h")
        self.assertEqual(tcc_market_views.fmt_age(3.25), "3.2d")


if __name__ == "__main__":
    unittest.main()
