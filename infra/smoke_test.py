"""Upload a small S3 object and copy it into a Unity Catalog volume."""

from __future__ import annotations

import io

import os
from datetime import datetime, timezone
from uuid import uuid4

import boto3
from databricks.sdk import WorkspaceClient


def main() -> None:
    bucket = os.environ["S3_BUCKET"]
    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
    if not region:
        raise RuntimeError("Set AWS_REGION or AWS_DEFAULT_REGION")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    key = f"smoke-test/{stamp}-{uuid4().hex}.txt"
    payload = f"payment-settlement-reconciliation smoke test {stamp}\n".encode()

    s3 = boto3.client("s3", region_name=region)
    s3.put_object(Bucket=bucket, Key=key, Body=payload, ContentType="text/plain")
    response = s3.get_object(Bucket=bucket, Key=key)
    copied_bytes = response["Body"].read()
    response["Body"].close()

    filename = key.rsplit("/", 1)[-1]
    volume_path = f"/Volumes/workspace/recon/landing/{filename}"
    workspace = WorkspaceClient()
    workspace.files.upload(volume_path, io.BytesIO(copied_bytes), overwrite=True)

    print(f"Uploaded s3://{bucket}/{key}")
    print(f"Copied to {volume_path}")


if __name__ == "__main__":
    main()
