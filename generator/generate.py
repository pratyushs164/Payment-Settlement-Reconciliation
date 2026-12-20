"""Generate deterministic synthetic gateway, bank, ledger, and fault truth data."""

import argparse
import csv
import hashlib
import json
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "olist"
BANKS = ("bank_a", "bank_b", "bank_c")
ELIGIBLE = {"credit_card", "debit_card", "boleto"}
PAYMENT_FAULTS = ("duplicate_webhook", "missing_bank_row", "wrong_amount", "partial_refund", "missing_ledger_row")
FILE_FAULTS = ("late_file", "re_sent_file")


def paise(value):
    return int((Decimal(value) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def utc_timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def event_id(payment_id, event_type):
    return hashlib.sha256(f"{payment_id}{event_type}".encode()).hexdigest()[:16]


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def generate(start, end, seed, out, config_path=None, truth_out=None):
    start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
    if end_date < start_date:
        raise ValueError("--end must be on or after --start")
    config_path = Path(config_path) if config_path else Path(__file__).with_name("config.json")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    rates = config["fault_rates"]
    file_rates = config.get("file_fault_rates", {})
    for name in PAYMENT_FAULTS:
        if not 0 <= rates.get(name, 0) <= 1:
            raise ValueError(f"fault rate {name} must be between 0 and 1")
    if sum(rates.get(name, 0) for name in PAYMENT_FAULTS) > 1:
        raise ValueError("payment fault rates must sum to at most 1")
    for name in FILE_FAULTS:
        if not 0 <= file_rates.get(name, 0) <= 1:
            raise ValueError(f"file fault rate {name} must be between 0 and 1")
    if sum(file_rates.get(name, 0) for name in FILE_FAULTS) > 1:
        raise ValueError("file fault rates must sum to at most 1")

    rng = random.Random(seed)
    orders = {r["order_id"]: r for r in read_csv(RAW / "olist_orders_dataset.csv")}
    first_seller = {}
    for item in read_csv(RAW / "olist_order_items_dataset.csv"):
        oid = item["order_id"]
        if oid not in first_seller or int(item["order_item_id"]) < first_seller[oid][0]:
            first_seller[oid] = (int(item["order_item_id"]), item["seller_id"])

    payments = []
    for row in read_csv(RAW / "olist_order_payments_dataset.csv"):
        order = orders.get(row["order_id"])
        if not order or not order.get("order_purchase_timestamp"):
            continue
        purchased = datetime.fromisoformat(order["order_purchase_timestamp"])
        if not start_date <= purchased.date() <= end_date:
            continue
        kind = row["payment_type"].strip().lower()
        if kind not in ELIGIBLE:
            continue
        payment_id = f'{row["order_id"]}-{row["payment_sequential"]}'
        payments.append({"payment_id": payment_id, "order_id": row["order_id"],
                         "payment_type": kind, "payment_paise": paise(row["payment_value"]),
                         "merchant_id": first_seller.get(row["order_id"], (0, ""))[1],
                         "bank": rng.choice(BANKS), "purchase_ts": utc_timestamp(order["order_purchase_timestamp"]),
                         "date": purchased.date().isoformat()})

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    truth_out = Path(truth_out) if truth_out else ROOT / "data" / "truth"
    if truth_out.resolve() == out.resolve() or out.resolve() in truth_out.resolve().parents:
        raise ValueError("--truth-out must be separate from and outside --out")
    gateway_by_day, bank_rows = {}, []
    ledger, truth = [], []
    for p in payments:
        fee = p["payment_paise"] * int(config["fee_rate_bps"]) // 10000
        tax = fee * int(config["tax_rate_bps"]) // 10000
        settlement = p["payment_paise"] - fee - tax
        event = {"event_id": event_id(p["payment_id"], "payment"), "event_ts": p["purchase_ts"],
                 "bank": p["bank"], "payment_id": p["payment_id"], "order_id": p["order_id"],
                 "merchant_id": p["merchant_id"], "payment_type": p["payment_type"],
                 "amount_paise": p["payment_paise"], "event": "payment", "event_paise": p["payment_paise"]}
        gateway_by_day.setdefault(p["date"], []).append(event)
        bankrow = {"payment_id": p["payment_id"], "order_id": p["order_id"], "merchant_id": p["merchant_id"],
                   "utr": hashlib.sha256(f'{p["bank"]}{p["payment_id"]}'.encode()).hexdigest()[:20],
                   "payment_paise": p["payment_paise"], "fee_paise": fee, "tax_paise": tax,
                   "settlement_paise": settlement,
                   "settlement_date": (date.fromisoformat(p["date"]) + timedelta(days=1)).isoformat()}
        ledrow = {"payment_id": p["payment_id"], "merchant_id": p["merchant_id"],
                  "gross_paise": p["payment_paise"], "fee_paise": fee, "tax_paise": tax,
                  "net_paise": settlement, "status": "captured", "updated_at": p["purchase_ts"]}
        draw = rng.random()
        cumulative = 0
        fault = None
        for name in PAYMENT_FAULTS:
            cumulative += rates.get(name, 0)
            if draw < cumulative:
                fault = name
                break
        if fault:
            truth.append({"payment_id": p["payment_id"], "fault": fault, "bank": p["bank"], "date": p["date"]})
            if fault == "duplicate_webhook":
                gateway_by_day[p["date"]].append(dict(event))
            elif fault == "missing_bank_row":
                bankrow = None
            elif fault == "wrong_amount":
                bankrow["payment_paise"] += 1
            elif fault == "partial_refund":
                refund = max(1, p["payment_paise"] // 2)
                refund_event = {**event, "event_id": event_id(p["payment_id"], "refund"),
                                "event": "refund", "event_paise": -refund}
                gateway_by_day[p["date"]].append(refund_event)
                bankrow["settlement_paise"] -= refund
                ledrow["net_paise"] -= refund
                ledrow["status"] = "partially_refunded"
            elif fault == "missing_ledger_row":
                ledrow = None
        if bankrow:
            bank_rows.append(bankrow)
        if ledrow:
            ledger.append(ledrow)

    for day, rows in sorted(gateway_by_day.items()):
        path = out / "gateway" / f"date={day}" / "events.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    bank_fields = ["payment_id", "order_id", "merchant_id", "utr", "payment_paise", "fee_paise", "tax_paise", "settlement_paise", "settlement_date"]
    grouped = {}
    payment_banks = {p["payment_id"]: p["bank"] for p in payments}
    for row in bank_rows:
        grouped.setdefault((payment_banks[row["payment_id"]], row["settlement_date"]), []).append(row)
    file_truth = []
    for (bank, settled), rows in sorted(grouped.items()):
        folder = out / "banks" / f"bank={bank}" / f"date={settled}"
        write_csv(folder / "settlement.csv", rows, bank_fields)
        draw = rng.random()
        cumulative = 0
        file_fault = None
        for name in FILE_FAULTS:
            cumulative += file_rates.get(name, 0)
            if draw < cumulative:
                file_fault = name
                break
        if file_fault == "late_file":
            file_truth.append({"bank": bank, "date": settled, "fault": file_fault,
                               "delay_days": rng.randint(1, 2)})
        elif file_fault == "re_sent_file":
            write_csv(folder / "settlement_v2.csv", rows, bank_fields)
            file_truth.append({"bank": bank, "date": settled, "fault": file_fault, "delay_days": ""})
    write_csv(out / "ledger" / "ledger.csv", ledger,
              ["payment_id", "merchant_id", "gross_paise", "fee_paise", "tax_paise", "net_paise", "status", "updated_at"])
    write_csv(truth_out / "manifest.csv", truth, ["payment_id", "fault", "bank", "date"])
    write_csv(truth_out / "file_faults.csv", file_truth, ["bank", "date", "fault", "delay_days"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--truth-out")
    parser.add_argument("--config")
    args = parser.parse_args()
    generate(args.start, args.end, args.seed, args.out, args.config, args.truth_out)


if __name__ == "__main__":
    main()
