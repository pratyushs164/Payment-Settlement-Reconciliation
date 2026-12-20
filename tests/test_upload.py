from pathlib import Path

from infra.upload import upload_files


class StubS3:
    def __init__(self, existing=()):
        self.existing = set(existing)
        self.uploads = []

    def head_object(self, Bucket, Key):
        if (Bucket, Key) not in self.existing:
            from botocore.exceptions import ClientError

            raise ClientError(
                {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            )
        return {}

    def upload_file(self, filename, bucket, key):
        self.uploads.append((Path(filename).read_bytes(), bucket, key))


def test_upload_preserves_paths_skips_existing_and_ignores_truth(tmp_path, capsys, monkeypatch):
    import infra.upload as uploader

    src = tmp_path / "data"
    (src / "generated" / "banks/bank=bank_a/date=2018-03-02").mkdir(parents=True)
    (src / "generated" / "banks/bank=bank_a/date=2018-03-02/settlement.csv").write_text("new")
    (src / "truth").mkdir()
    (src / "truth" / "manifest.csv").write_text("secret")
    monkeypatch.setattr(uploader, "TRUTH_ROOT", (src / "truth").resolve())
    client = StubS3({("payments", "landing/generated/banks/bank=bank_a/date=2018-03-02/settlement.csv")})

    uploaded, skipped = upload_files(src, "payments", client)

    assert (uploaded, skipped) == (0, 1)
    assert client.uploads == []
    assert "Uploaded: 0; skipped: 1" in capsys.readouterr().out


def test_dry_run_does_not_upload(tmp_path):
    src = tmp_path / "generated"
    src.mkdir()
    (src / "ledger.csv").write_text("data")
    client = StubS3()

    assert upload_files(src, "payments", client, dry_run=True) == (1, 0)
    assert client.uploads == []
