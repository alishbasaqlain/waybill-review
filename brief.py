"""Generate a reviewer's evidence packet, without sending a claim."""
import json
import sys
from decimal import Decimal

from review import load


def cad(value):
    return f"CAD {Decimal(value) / 100:,.2f}"


def packet(row):
    number = row["ref"]
    order = row["order"]
    record = {"invoice": number, "purchase_order": order, "review": row["action"],
              "team_hint": row["team"], "sources": [f"INV {number}"],
              "billed": cad(row["billed"]), "observations": [], "draft": None}
    if "terms" in row:
        record["sources"].append(f"PO {order}")
    if row["due"] is None:
        record["observations"].append(row["reason"])
        return record
    proof = row["proof"]
    record["sources"].append("Receipt " + proof["receipt"])
    record["supported"] = cad(row["due"])
    record["variance"] = cad(row["delta"])
    if row["base"] != row["target"]:
        record["observations"].append(
            f"Linehaul on PO {order} is {cad(row['target'])}. "
            f"The invoice lists {cad(row['base'])}.")
    if row["wait"] != row["allowed"]:
        record["observations"].append(
            f"Receipt {proof['receipt']} shows {row['minutes']} minutes on site. "
            f"PO {order} includes {row['free']} free minutes. "
            f"{row['blocks']} complete half-hour blocks support {cad(row['allowed'])} "
            f"in detention charges. The invoice lists {cad(row['wait'])}.")
    if record["observations"]:
        record["draft"] = (f"Please review invoice {number}. "
                           + " ".join(record["observations"])
                           + " Please send a corrected invoice or the supporting amendment.")
    return record


if __name__ == "__main__":
    rows = load()
    if len(sys.argv) != 2 or sys.argv[1] not in rows:
        sys.exit("Choose an invoice: " + ", ".join(rows))
    print(json.dumps(packet(rows[sys.argv[1]]), indent=2))
