"""Reconcile three independent fixture feeds in integer cents."""
import csv
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from triage import suggest

ROOT = Path(__file__).resolve().parent


def feed(name):
    with (ROOT / (name + ".csv")).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def cents(value):
    if not value.isascii() or not value.isdigit() or len(value) > 9:
        raise ValueError("Invalid nonnegative integer")
    return int(value)


def reconcile(invoice, orders, receipts):
    """Check one invoice. Use reconcile_batch for checks across invoices."""
    return reconcile_batch(orders, receipts, [invoice])[invoice["ref"]]


def price(invoice, matches, proofs, *, duplicate_bill=False, reused_receipt=False):
    base, wait = cents(invoice["base_cents"]), cents(invoice["wait_cents"])
    item = dict(invoice, billed=base + wait, base=base, wait=wait,
                team=suggest(invoice["note"]), due=None, delta=None,
                action="Hold for review", reason="Check order", lane="Unverified")
    if len(matches) != 1 or matches[0]["carrier"] != invoice["carrier"]:
        return item
    order = matches[0]
    item.update(lane=order["origin"] + " → " + order["destination"], terms=order)
    if duplicate_bill:
        item["reason"] = "Multiple invoices for order"
        return item
    if len(proofs) != 1:
        item["reason"] = "Missing receipt" if not proofs else "Conflicting receipts"
        return item
    if reused_receipt:
        item["reason"] = "Receipt reused across orders"
        return item
    proof = proofs[0]
    try:
        start, end = (datetime.strptime(proof[k], "%Y-%m-%dT%H:%M")
                      for k in ("arrival", "departure"))
    except ValueError:
        item["reason"] = "Invalid timestamps"
        return item
    minutes = int((end - start).total_seconds() // 60)
    if not 0 <= minutes <= 1440:
        item["reason"] = "Check dock times"
        return item
    free = cents(order["free_minutes"])
    blocks = max(0, minutes - free) // 30
    rate = cents(order["hour_cents"])
    if rate % 2:
        raise ValueError("Half-hour rate must resolve to whole cents")
    allowed = blocks * (rate // 2)
    target = cents(order["base_cents"])
    reasons = []
    if base != target:
        reasons.append("Linehaul rate")
    if wait != allowed:
        reasons.append("Detention")
    item.update(proof=proof, minutes=minutes, free=free, blocks=blocks,
                allowed=allowed, target=target, due=target + allowed,
                delta=base + wait - target - allowed,
                reason=" + ".join(reasons) or "Matched",
                action="Request correction" if reasons else "Mark reviewed")
    return item


def by_order(records):
    index = defaultdict(list)
    for row in records:
        index[row["order"]].append(row)
    return index


def reconcile_batch(orders, receipts, invoices):
    """One order covers one shipment. Never pick a winner by CSV row order."""
    terms = by_order(orders)
    proofs = by_order(receipts)
    receipt_counts = Counter(p["receipt"] for p in receipts)
    bill_counts = Counter(i["order"] for i in invoices)
    rows = {}
    for bill in invoices:
        ref, key = bill["ref"], bill["order"]
        if ref in rows:
            raise ValueError("Duplicate invoice reference")
        evidence = proofs[key]
        rows[ref] = price(
            bill, terms[key], evidence,
            duplicate_bill=bill_counts[key] > 1,
            reused_receipt=len(evidence) == 1 and receipt_counts[evidence[0]["receipt"]] > 1,
        )
    return rows


def load():
    return reconcile_batch(*(feed(name) for name in ("orders", "receipts", "invoices")))
