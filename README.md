# Waybill Review

A freight carrier bills three hours of waiting time. The gate receipt says the truck arrived at 08:10 and left at 10:10. The purchase order includes an hour at no charge. Which amount should the reviewer challenge?

Waybill joins the three records and shows the arithmetic beside the carrier's original note. In invoice 8842, the supported detention charge is **CAD 60**. The difference is **CAD 120**. A reviewer can request a correction or escalate for a second opinion. Both actions stay local.

![Invoice 8842 in the running review desk](docs/desk.png)

## Try it

Use Python 3.10 or newer. The app and core tests use only the standard library.

```sh
python app.py
```

Open **http://127.0.0.1:8060**. On invoice 8842, select **Request correction**, confirm, and reload. The decision persists. Open **Exceptions** and look at 8843. Its receipt is missing, so there is no supported amount. A missing receipt does not mean a zero-dollar bill.

To inspect the draft without writing to the ledger, run:

```sh
python brief.py 8842
python brief.py 8843
```

The first command prints a JSON evidence packet with a suggested correction request. The second leaves the draft empty. [See the hold queue](docs/hold.png).

## A duplicate that slipped through

I copied invoice 8845, gave it a new invoice number and left order 7166 alone. Both copies passed the original check. Each had a matching price and the same valid receipt.

This demo assumes one bill per order and unique receipt numbers across the batch. It now indexes the whole batch before pricing. Both copies go on hold, whichever arrives first. A receipt used on two different orders also blocks both. Split billing needs a separate allocation rule. [Regression tests](tests/test_duplicates.py)

## What runs where

| Stage | Input and output | Boundary |
| --- | --- | --- |
| Intake | Three local CSV feeds keyed by order and carrier | A duplicate invoice ID stops import. Ambiguous proof or an unmatched order blocks reconciliation. |
| Triage | The carrier note goes to a local multinomial naive Bayes classifier | Twelve hand-written training examples, three teams. It abstains with too little evidence or a close score. The prediction only affects a suggestion. |
| Reconciliation | Python compares linehaul and completed half-hour blocks separately in cents | Opposite line errors cannot cancel each other. All times use the same local clock. |
| Drafting | A template reads verified amounts and record IDs | No raw note text enters the draft. No model call, payment or outbound message. |
| Review | The server validates the selected action and record revision, then writes a SQLite event | One event per invoice revision. Matching retries are harmless. Conflicting writes require a refresh. |

**Trade-offs.** A small local classifier keeps notes on the machine and makes the demo reproducible. Its accuracy on real carrier correspondence is unknown. The rules use fictional purchase terms. A single process reads fixtures on startup and listens on loopback. This is a single-operator demo without authentication, integrations or real accounts. Use synthetic data only.

## Check the evidence

```sh
python -m unittest discover -s tests -v
node --check desk.js
```

The browser test uses a temporary ledger. Install Playwright 1.52.0 in a virtual environment and set CHROME_BIN to a Chrome executable if needed. Run `python browser_check.py`. The [workflow](.github/workflows/check.yml) runs the same journey on Ubuntu and saves the resulting desktop and mobile screenshots.

| Requirement | Expected result | Check |
| --- | --- | --- |
| R1 · Price the batch | Four matches, three discrepancies totaling CAD 207.50 and one unpriced hold across eight fictional invoices | test_batch, test_clock_boundaries, test_offsetting_errors |
| R2 · Withhold unsupported output | Unknown order, conflicting proof, invalid clock or missing receipt cannot clear a bill | test_conflicting_documents, test_bad_time, test_guard, test_suppress_drafts |
| R3 · Preserve decisions | Cancel changes nothing. Confirm, retry and reload preserve one event. Changed evidence requires a fresh decision. | browser_check.py, test_http, test_race_and_restart, test_changed_evidence |

The batch is a regression fixture, not a model benchmark or evidence of money recovered. No paid services are needed.

## Recovery

Stop the process before changing the CSV files. Back up the three feeds together with desk.sqlite. Restart to recompute the queue. To reset the demo, move the database aside while stopped. To roll back, restore the matching code, inputs and database together. For a shared deployment the next steps would include authenticated reviewer identities, tenant isolation, durable import history and a separate approval-controlled delivery service.
