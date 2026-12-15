"""The page contains only the stock counts and request cases the three runs agreed on."""

import json
import unittest
from unittest.mock import patch

from duet_lab import order_page
from duet_lab.arena import LabError
from duet_lab.report import ROOT, read_recording


class OrderPage(unittest.TestCase):
    def test_visible_data_comes_from_all_three_recordings(self):
        result = order_page.html()
        self.assertEqual((ROOT / "docs/orders.html").read_text(), result)
        data = json.loads(result.split('id="observations">', 1)[1].split("</script>", 1)[0])
        self.assertNotIn("@@", result)
        self.assertNotIn("fetch(", result)
        self.assertNotIn("localStorage", result)
        self.assertNotIn("image_id", result)
        for suffix in ("", ".linux", ".guests"):
            raw = read_recording(ROOT / "examples" / f"reservations{suffix}.json")
            self.assertEqual(data["transactions"], raw["transactions"])
            self.assertEqual(data["final"], raw["final"]["a"])
            self.assertEqual(data["requests"], raw["requests"])
            self.assertEqual(data["before"], raw["interrupted"]["before"]["b"])
        self.assertEqual(data["transactions"]["new_id_new_order"]["remaining"], 1)
        self.assertEqual(data["final"]["remaining"], 4)

    def test_a_changed_guest_observation_prevents_regeneration(self):
        def changed(path):
            data = read_recording(path)
            if path.name.endswith(".guests.json"):
                data["transactions"]["changed_order"]["pending"] = 4
            return data

        with patch.object(order_page, "read_recording", side_effect=changed), self.assertRaises(LabError):
            order_page.html()
