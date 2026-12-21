"""Exercise the batch command with temporary, entirely fictional CSV files."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class BatchVolume(unittest.TestCase):
    def test_ten_thousand_invoices(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with (folder / "orders.csv").open("w", encoding="utf-8") as orders, \
                 (folder / "receipts.csv").open("w", encoding="utf-8") as receipts, \
                 (folder / "invoices.csv").open("w", encoding="utf-8") as bills:
                orders.write("order,carrier,origin,destination,base_cents,free_minutes,hour_cents\n")
                receipts.write("order,receipt,arrival,departure\n")
                bills.write("ref,order,carrier,base_cents,wait_cents,note\n")
                for i in range(10_000):
                    rate = 10000 + i
                    orders.write(f"{i},Demo,Hamilton,Toronto,{rate},60,6000\n")
                    # 1 in 10 has no proof. Another 1 in 10 has offsetting charges.
                    if i % 10 != 0:
                        receipts.write(f"{i},R{i},2026-01-01T08:00,2026-01-01T09:30\n")
                    gap = 3000 if i % 10 == 1 else 0
                    bills.write(f"I{i},{i},Demo,{rate-gap},{3000+gap},\n")

            run = subprocess.run(
                [sys.executable, str(Path(__file__).resolve().parents[1] / "batch.py"),
                 tmp, "--exceptions-only"], check=True, text=True, capture_output=True)
            rows = [json.loads(line) for line in run.stdout.splitlines()]
            self.assertEqual(len(rows), 2000)
            for n in range(1000):
                hold, correction = rows[2*n:2*n+2]
                self.assertEqual(hold["invoice"], f"I{10*n}")
                self.assertIsNone(hold["variance_cents"])
                self.assertEqual(hold["reason"], "Missing receipt")
                self.assertEqual(correction["invoice"], f"I{10*n+1}")
                self.assertEqual(correction["variance_cents"], 0)
                self.assertEqual(correction["action"], "Request correction")
