import csv
import json

from generator.generate import PAYMENT_FAULTS, generate


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def run(out, truth, start="2017-10-01", end="2017-10-03", seed=73, config=None):
    generate(start, end, seed, out, config, truth)


def test_seed_reproduces_identical_files(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    run(first, tmp_path / "truth1")
    run(second, tmp_path / "truth2")
    files1 = {p.relative_to(first): p.read_bytes() for p in first.rglob("*") if p.is_file()}
    files2 = {p.relative_to(second): p.read_bytes() for p in second.rglob("*") if p.is_file()}
    assert files1 == files2
    assert (tmp_path / "truth1/manifest.csv").read_bytes() == (tmp_path / "truth2/manifest.csv").read_bytes()


def test_fault_manifest_events_and_bank_schema(tmp_path):
    out, truth = tmp_path / "out", tmp_path / "truth"
    run(out, truth, "2017-10-01", "2017-10-31", 73)
    manifest = read_rows(truth / "manifest.csv")
    per_payment = {}
    for row in manifest:
        per_payment[row["payment_id"]] = per_payment.get(row["payment_id"], 0) + 1
    assert all(count <= 1 for count in per_payment.values())
    assert len(manifest) == sum(per_payment.values())
    assert all(row["fault"] in PAYMENT_FAULTS for row in manifest)

    events = []
    for path in (out / "gateway").glob("date=*/events.jsonl"):
        events.extend(json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    by_payment = {}
    for event in events:
        by_payment.setdefault(event["payment_id"], []).append(event)
    for payment_id, rows in by_payment.items():
        if len(rows) == 2 and rows[0]["event"] == "payment" and rows[1]["event"] == "payment":
            assert rows[0]["event_id"] == rows[1]["event_id"]
    duplicate_ids = {r["payment_id"] for r in manifest if r["fault"] == "duplicate_webhook"}
    assert all(len([e for e in by_payment[pid] if e["event"] == "payment"]) == 2 for pid in duplicate_ids)
    bank_files = list((out / "banks").glob("bank=*/date=*/settlement.csv"))
    assert bank_files
    assert all("re_sent" not in read_rows(path)[0] for path in bank_files if read_rows(path))


def test_money_totals_with_faults_disabled(tmp_path):
    out, truth = tmp_path / "out", tmp_path / "truth"
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"fee_rate_bps": 250, "tax_rate_bps": 1800,
                                  "fault_rates": {fault: 0 for fault in PAYMENT_FAULTS}}), encoding="utf-8")
    run(out, truth, config=config)
    ledger = read_rows(out / "ledger/ledger.csv")
    assert ledger
    for row in ledger:
        gross, fee, tax, net = (int(row[k]) for k in ("gross_paise", "fee_paise", "tax_paise", "net_paise"))
        assert gross == fee + tax + net
        assert row["status"] == "captured"


def test_one_month_default_rates_completes(tmp_path):
    out, truth = tmp_path / "monthly", tmp_path / "monthly-truth"
    run(out, truth, "2017-10-01", "2017-10-31", 2026)
    assert (out / "ledger/ledger.csv").is_file()
    assert (truth / "manifest.csv").is_file()
