"""Upload generated files to the S3 landing prefix without overwriting objects."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import boto3
from botocore.exceptions import ClientError


REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
TRUTH_ROOT = (REPOSITORY_ROOT / "data" / "truth").resolve()


def _is_truth_path(path: Path) -> bool:
    try:
        path.resolve().relative_to(TRUTH_ROOT)
        return True
    except ValueError:
        return False


def _object_exists(client, bucket: str, key: str) -> bool:
    try:
        client.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if code in {"404", "NoSuchKey", "NotFound"} or status == 404:
            return False
        raise


def upload_files(src: Path, bucket: str, client, dry_run: bool = False) -> tuple[int, int]:
    """Upload files under src and return (uploaded, skipped) counts."""
    src = src.resolve()
    if not src.is_dir():
        raise ValueError(f"Source directory does not exist: {src}")
    if _is_truth_path(src):
        raise ValueError("Refusing to read data/truth")

    uploaded = skipped = 0
    files = sorted(path for path in src.rglob("*") if path.is_file() and not _is_truth_path(path))
    for path in files:
        key = "landing/" + path.relative_to(src).as_posix()
        if _object_exists(client, bucket, key):
            skipped += 1
            continue
        if not dry_run:
            client.upload_file(str(path), bucket, key)
        uploaded += 1

    print(f"Uploaded: {0 if dry_run else uploaded}; skipped: {skipped}" + (f"; dry-run candidates: {uploaded}" if dry_run else ""))
    return uploaded, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, default=Path("data/generated"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    bucket = os.environ["S3_BUCKET"]
    client = boto3.client("s3")
    upload_files(args.src, bucket, client, args.dry_run)


if __name__ == "__main__":
    main()
