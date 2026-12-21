import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from batch import main


class ImportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.orders = self.folder / "orders.csv"
        self.orders.write_text(
            "order,carrier,origin,destination,base_cents,free_minutes,hour_cents\n"
            "001,Acme,Montréal,Ottawa,10000,60,6000\n", encoding="utf-8-sig")
        self.receipts = self.folder / "receipts.csv"
        self.receipts.write_text(
            "receipt,order,arrival,departure\n"
            "R1,001,2026-02-01T23:00,2026-02-02T00:30\n", encoding="utf-8")
        self.bills = self.folder / "invoices.csv"
        self.bills.write_text(
            'ref,order,carrier,base_cents,wait_cents,note\n'
            ' 010 , 001 ,Acme,7000,6000,"private, quoted note"\n', encoding="utf-8")

    def run_batch(self):
        out = io.StringIO()
        with redirect_stdout(out):
            main([str(self.folder), "--exceptions-only"])
        return out.getvalue()

    def reject(self, message):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            main([str(self.folder)])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn(message, err.getvalue())
        self.assertEqual(out.getvalue(), "")

    def test_zero_net_error_is_an_exception(self):
        output = self.run_batch()
        self.assertNotIn("private", output)
        item = json.loads(output)
        self.assertEqual((item["invoice"], item["order"], item["receipt"]), ("010", "001", "R1"))
        self.assertEqual(item["variance_cents"], 0)
        self.assertEqual(item["linehaul_variance_cents"], -3000)
        self.assertEqual(item["detention_variance_cents"], 3000)
        self.assertEqual(item["action"], "Request correction")

    def test_missing_timestamp_holds_bill(self):
        self.receipts.write_text("order,receipt,arrival,departure\n001,R1,,\n", encoding="utf-8")
        item = json.loads(self.run_batch())
        self.assertIsNone(item["supported_cents"])
        self.assertIsNone(item["variance_cents"])

    def test_extra_or_missing_cells_and_empty_keys(self):
        header = "ref,order,carrier,base_cents,wait_cents,note\n"
        for bad in ("x,001,Acme,1,0", "x,001,Acme,1,0,note,more", "x,  ,Acme,1,0,"):
            self.bills.write_text(header + bad, encoding="utf-8")
            self.reject("invoices.csv line 2")

    def test_duplicate_header(self):
        self.receipts.write_text("order,receipt,arrival,arrival,departure\n", encoding="utf-8")
        self.reject("receipts.csv needs")

    def test_no_partial_output_on_bad_last_record(self):
        with self.bills.open("a", encoding="utf-8") as stream:
            stream.write("011,002,Acme,4.30,0,\n")
        self.reject("invoices.csv line 3: invalid base_cents")

    def test_duplicate_after_trimming(self):
        with self.bills.open("a", encoding="utf-8") as stream:
            stream.write("010,002,Acme,430,0,\n")
        self.reject("Duplicate invoice reference")

    def test_filter_omits_matches(self):
        self.bills.write_text("ref,order,carrier,base_cents,wait_cents,note\n"
                              "010,001,Acme,10000,3000,\n", encoding="utf-8")
        self.assertEqual(self.run_batch(), "")
