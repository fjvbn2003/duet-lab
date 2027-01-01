"""An order can match on both nodes while the receipt table exists on just one."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from handbook import sources


class ReceiptInventory(unittest.TestCase):
    def test_all_three_checks_reach_both_standalone_languages(self):
        for lang, sub, suffix in [("ko", "ko/", "-KO"), ("en", "", "")]:
            folder = sources.ROOT / "docs/cases" / sub
            page = (folder / "pgduet.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('id="missing-receipt"'), 1, lang)
            self.assertEqual(page.count('href="#missing-receipt"'), 1)
            self.assertNotIn("<script", page)
            self.assertNotIn('id="missing-receipt"', (folder / "sqliteduet.html").read_text(encoding="utf-8"))
            for name, code in [("plain", 0), ("all", 2), ("required", 1)]:
                self.assertEqual(page.count(f'for="choose-{name}"'), 1)
                start = f'<article id="read-{name}"'
                self.assertEqual(page.count(start), 1)
                result = page.split(start, 1)[1].split("</article>", 1)[0]
                self.assertIn(f'<strong class="rc">{code}</strong>', result)
                self.assertIn("public.receipts", result)
                self.assertNotIn("--wait", result)
                if code == 1:
                    command = result.split("<code>", 1)[1].split("</code>", 1)[0]
                    self.assertEqual(
                        command.replace("<span>", "").replace("</span>", ""),
                        "pgduet verify --all-managed --require-table public.orders --require-table public.receipts",
                    )
            path = f"cases/{sub}pgduet.html#missing-receipt"
            wiki = sources.ROOT / f"wiki/Operations{suffix}.md"
            self.assertIn(sources.SITE + path, wiki.read_text(encoding="utf-8"))
            guide = (sources.ROOT / "docs/guide.html").read_text(encoding="utf-8")
            self.assertIn(f'href="{sources.SITE}{path}"', guide)

    def test_record_keeps_inventory_distinct_from_membership(self):
        from handbook import receipt_inventory as record

        source = Path(record.__file__).with_suffix(".json")
        data = json.loads(source.read_bytes())
        self.assertEqual(record.checked(data), [0, 2, 1])
        self.assertEqual(data["orders"], {"a": 700, "b": 700})
        self.assertEqual(data["receipts"], {"a": None, "b": 700})
        self.assertEqual(data["managed"], {"a": ["public.orders"], "b": ["public.orders"]})
        self.assertEqual(data["order_id"], 43)
        self.assertEqual(len(data["runs"]), 4)
        for change in (
            {"orders": {"a": 700, "b": 701}},
            {"receipts": {"a": 700, "b": 700}},
            {"managed": {"a": ["public.receipts"], "b": ["public.receipts"]}},
            {"order_id": 44},
            {"client": "a" * 40},
            {"runs": data["runs"] * 2},
            {"outside": 1},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                record.checked({**data, **change})
        for pos in range(4):
            for key, value in (
                ("exits", [0, 0, 0]), ("exits", [False, 2, 1]), ("heartbeat_unchanged", False),
                ("node_a", "19"), ("init_exit", 1), ("mode", "unknown"),
            ):
                edited = deepcopy(data)
                edited["runs"][pos][key] = value
                with self.subTest(pos=pos, key=key, value=value), self.assertRaises(ValueError):
                    record.checked(edited)
