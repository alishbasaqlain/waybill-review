import unittest

from brief import packet
from review import load


class BriefTest(unittest.TestCase):
    def test_evidence(self):
        packet_8842 = packet(load()["8842"])
        self.assertEqual(packet_8842["sources"], ["INV 8842", "PO 7148", "Receipt 6152"])
        self.assertEqual(packet_8842["variance"], "CAD 120.00")
        self.assertIn("2 complete half-hour blocks", packet_8842["draft"])

    def test_suppress_drafts(self):
        for ref in ("8843", "8845"):
            self.assertIsNone(packet(load()[ref])["draft"])

    def test_no_note_in_draft(self):
        row = load()["8842"]
        row["note"] = "Sensitive free text"
        self.assertNotIn("Sensitive", str(packet(row)))
