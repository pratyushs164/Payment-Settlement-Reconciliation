from infra.s3_to_volume import missing_files


def test_missing_files_keeps_relative_paths_and_ignores_other_prefixes():
    keys = [
        "landing/banks/bank=bank_a/date=2018-03-02/settlement.csv",
        "landing/ledger/ledger.csv",
        "other/file.csv",
    ]
    existing = {"ledger/ledger.csv"}

    assert missing_files(keys, existing) == [
        ("landing/banks/bank=bank_a/date=2018-03-02/settlement.csv",
         "banks/bank=bank_a/date=2018-03-02/settlement.csv")
    ]
