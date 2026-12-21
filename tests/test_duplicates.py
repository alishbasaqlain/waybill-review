import unittest

from brief import packet
from review import feed, reconcile_batch


class DuplicateEvidence(unittest.TestCase):
    def setUp(self):
        self.orders = feed("orders")
        self.receipts = feed("receipts")
        self.bills = feed("invoices")

    def assert_held(self, row, reason):
        self.assertEqual(row["reason"], reason)
        self.assertEqual(row["action"], "Hold for review")
        self.assertIsNone(row["due"])
        self.assertIsNone(row["delta"])
        self.assertIsNone(packet(row)["draft"])

    def test_second_invoice_number_for_same_order_holds_both(self):
        copy = dict(self.bills[3], ref="8845-B")
        for bills in ([copy] + self.bills, self.bills + [copy]):
            rows = reconcile_batch(self.orders, self.receipts, bills)
            for ref in ("8845", "8845-B"):
                self.assert_held(rows[ref], "Multiple invoices for order")
            self.assertEqual(rows["8842"]["delta"], 12000)

    def test_receipt_number_repeated_on_different_orders(self):
        self.receipts[0]["receipt"] = self.receipts[2]["receipt"]
        rows = reconcile_batch(self.orders, self.receipts, self.bills)
        for ref in ("8842", "8845"):
            self.assert_held(rows[ref], "Receipt reused across orders")
        self.assertEqual(rows["8846"]["reason"], "Matched")

    def test_conflicting_proofs_also_block_reuse_elsewhere(self):
        self.receipts.append(dict(self.receipts[0], order="7166"))
        rows = reconcile_batch(self.orders, self.receipts, self.bills)
        self.assert_held(rows["8842"], "Receipt reused across orders")
        self.assert_held(rows["8845"], "Conflicting receipts")
