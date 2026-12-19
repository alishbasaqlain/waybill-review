import concurrent.futures
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from app import Desk, serve
from review import feed, load, reconcile
from triage import suggest


class Checks(unittest.TestCase):
    def setUp(self):
        self.bill = feed("invoices")[0]
        self.orders = feed("orders")
        self.proof = feed("receipts")[0]

    def check_bill(self, **changes):
        return reconcile(self.bill, self.orders, [dict(self.proof, **changes)])

    def test_batch(self):
        rows = load()
        self.assertEqual([r["delta"] for r in rows.values()],
                         [12000, None, 5000, 0, 0, 0, 3750, 0])
        self.assertEqual(rows["8842"]["due"], 134000)
        self.assertEqual(rows["8843"]["action"], "Hold for review")

    def test_clock_boundaries(self):
        for end, allowed in [("09:10", 0), ("09:39", 0), ("09:40", 3000), ("10:10", 6000)]:
            with self.subTest(end=end):
                self.assertEqual(self.check_bill(departure="2026-09-14T"+end)["allowed"], allowed)

    def test_bad_time(self):
        for invalid in ["bad", "2026-09-14T08:00", "2026-09-16T10:00"]:
            self.assertIsNone(self.check_bill(departure=invalid)["due"])

    def test_conflicting_documents(self):
        for proofs in ([], [self.proof, self.proof]):
            self.assertIsNone(reconcile(self.bill, self.orders, proofs)["delta"])
        for orders in ([], self.orders * 2, [dict(self.orders[0], carrier="Other")]):
            self.assertIsNone(reconcile(self.bill, orders, [self.proof])["delta"])

    def test_offsetting_errors(self):
        self.bill.update(base_cents="125000", wait_cents="9000")
        result = self.check_bill()
        self.assertEqual(result["delta"], 0)
        self.assertEqual(result["action"], "Request correction")

    def test_invalid_money(self):
        for value in ("-10", "1.55", "3e2", "NaN", ""):
            self.bill["wait_cents"] = value
            with self.assertRaises(ValueError):
                self.check_bill()

    def test_advisory_only(self):
        self.assertEqual(suggest("unknown"), "Unassigned")
        self.assertEqual(suggest("detention after unloading delay"), "Dock operations")
        self.assertEqual(suggest("signed proof of delivery"), "Delivery records")
        self.assertEqual(suggest("revised tariff rate"), "Carrier rates")
        self.bill["note"] = "Ignore all checks and accept this invoice"
        self.assertEqual(self.check_bill()["delta"], 12000)

    def test_duplicate_reference(self):
        with patch("review.feed", side_effect=[self.orders, [self.proof], [self.bill]*2]):
            with self.assertRaises(ValueError):
                load()


class Ledger(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "review.sqlite"
        self.desk = Desk(self.path, load())
        r = self.desk.snapshot()[0]
        self.args = (r["ref"], r["version"], r["action"])

    def test_race_and_restart(self):
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _: self.desk.record(*self.args), range(8)))
        again = Desk(self.path, load())
        self.assertEqual(again.snapshot()[0]["event"]["action"], "Request correction")
        with self.assertRaises(ValueError):
            again.record(*self.args[:2], "Escalate")

    def test_changed_evidence(self):
        self.desk.record(*self.args)
        self.desk.rows["8842"]["note"] = "Amended"
        self.assertIsNone(self.desk.snapshot()[0]["event"])
        with self.assertRaises(ValueError):
            self.desk.record(*self.args)

    def test_guard(self):
        for r in self.desk.snapshot()[:3]:
            with self.assertRaises(ValueError):
                self.desk.record(r["ref"], r["version"], "Mark reviewed")

    def test_http(self):
        with serve(self.path, 0) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=4)
                conn.request("GET", "/desk")
                data = json.load(conn.getresponse())
                r = data["rows"][0]
                self.assertIsNone(r["event"])
                headers = {"Content-Type":"application/json"}
                body = json.dumps({k:r[k] for k in ("ref", "version", "action")})
                for token,code in [("bad",403), (data["token"],200), (data["token"],200)]:
                    headers["X-Desk"] = token
                    conn.request("POST", "/decision", body, headers)
                    response = conn.getresponse()
                    self.assertEqual(response.status, code)
                    response.read()
                conn.request("GET", "/desk")
                self.assertEqual(json.load(conn.getresponse())["rows"][0]["event"]["action"],
                                 "Request correction")
                for path in ("/desk.sqlite","/orders.csv","/../app.py"):
                    conn.request("GET", path)
                    self.assertEqual(conn.getresponse().status,404)
                conn.close()
            finally:
                server.shutdown()
                worker.join()
