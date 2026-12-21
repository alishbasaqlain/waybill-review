# Waybill Review

**[Try the live demo](https://alishbasaqlain.github.io/waybill-review/)** · [Check CSV files](#check-a-folder-of-csv-exports) · [Read the pricing code](review.py)

A local review desk for freight invoices. It checks the quoted freight rate against the purchase order and the waiting charge against the dock receipt.

On invoice **8842** the truck spent two hours at the dock. The first hour was free. At CAD 60 an hour, the carrier billed CAD 180 for a wait worth CAD 60. The reviewer can see the **CAD 120 difference** before deciding what to do.

![Invoice 8842 with its waiting time and price breakdown](docs/desk.png)

## Try the eight sample invoices

The live demo runs entirely in your tab. For an offline copy, download [the offline desk](docs/index.html) using GitHub's **Download raw file** button. Open it in a browser. You can inspect a correction draft, record a decision and reset the queue. Reloading clears the demo.

To keep decisions between sessions, run `python app.py` with Python 3.10 or newer and open [the local desk](http://127.0.0.1:8060). The app uses the standard library.

1. On **8842**, choose **Request correction**, confirm and reload. SQLite keeps the decision. No email or payment goes out.
2. Under **Exceptions**, open **8843**. [Its receipt is missing](docs/hold.png), so the supported amount stays blank.
3. Run `python brief.py 8842` to see the proposed correction with sources. Try `8843` to see why the draft is withheld.

The eight fictional bills have four matches, three discrepancies totalling CAD 207.50 and one hold. No money has been recovered.

## Check a folder of CSV exports

```sh
python batch.py . --exceptions-only
```

Replace the dot with a folder containing [invoices.csv](invoices.csv), [orders.csv](orders.csv) and [receipts.csv](receipts.csv). Keep the header names. Column order can vary. Use UTF-8, integer CAD cents and a single local clock. The contract pays only completed half hours after free time.

The command writes one JSON object per exception to standard output. Omit the flag to include matches. It leaves the browser ledger alone. Missing evidence gives a `null` variance. A malformed row or duplicate invoice ID stops the batch before any output.

### Why a zero variance can still need a correction

| Charge | Billed | Supported | Difference |
| --- | ---: | ---: | ---: |
| Freight | $70 | $100 | −$30 |
| Waiting time | $60 | $30 | +$30 |
| Total | $130 | $130 | $0 |

Filtering on the total would lose this invoice. The [import test](tests/test_batch.py) checks that both differences survive export.

### A duplicate that slipped through

I copied invoice 8845, gave it a new number and kept order 7166. Both copies passed the original check. Each had a matching price and the same valid receipt.

The [batch check](review.py) now groups bills by order before pricing. Both copies go on hold, whichever arrives first. A receipt used on two orders also blocks both. [Tests for both cases](tests/test_duplicates.py)

## Scope and checks

This assumes one bill per order and unique receipt IDs in each batch. It cannot allocate split bills or detect duplicates from previous imports. The [routing hint](triage.py) uses twelve handwritten notes and never affects pricing. The browser is a single-user demo with fictional data and no sign-in. Use synthetic inputs only.

```sh
python -m unittest discover -s tests -v
node --check desk.js
```

Run `python make_demo.py` after UI changes. The build only accepts the original eight-invoice fixture set.

The [volume test](tests/test_volume.py) generates 10,000 temporary invoices and checks that the command returns exactly 1,000 missing receipts and 1,000 offsetting errors. [GitHub Actions](https://github.com/alishbasaqlain/waybill-review/actions/workflows/check.yml) also runs [the Chrome walkthrough](browser_check.py) with Playwright 1.52.0 and a temporary database.

To reset the sample desk, stop the server and move `desk.sqlite` aside. Keep it with its three original CSV files if you want to restore the decisions later.
