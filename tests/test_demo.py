import json
import unittest
from unittest.mock import patch

from make_demo import ROOT, build


class OfflineDemo(unittest.TestCase):
    def test_published_page_matches_public_inputs(self):
        html = build()
        self.assertEqual((ROOT / "docs" / "index.html").read_text(encoding="utf-8"), html)
        self.assertNotIn('<script src=', html)
        self.assertNotIn('rel="stylesheet"', html)
        data = json.loads(html.split('id="sample-data" type="application/json">')[1].split("</script>")[0])
        self.assertEqual(len(data), 8)
        self.assertIn("Receipt 6152", data[0]["draft"])
        self.assertIsNone(data[1]["draft"])
        for row in data:
            self.assertNotIn("event", row)
            self.assertNotIn("token", row)

    def test_refuse_replaced_inputs(self):
        with patch("make_demo.FIXTURES", {"invoices.csv": "changed"}):
            with self.assertRaisesRegex(ValueError, "Restore"):
                build()
