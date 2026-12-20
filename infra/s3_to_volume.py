"""Mirror missing objects from the S3 landing prefix into a UC volume."""

from __future__ import annotations

import io
import os

import boto3
from databricks.sdk import WorkspaceClient


LANDING_PREFIX = "landing/"
DEFAULT_VOLUME_PATH = "/Volumes/workspace/recon/landing"


def missing_files(s3_keys, volume_paths, prefix: str = LANDING_PREFIX) -> list[tuple[str, str]]:
    """Return (S3 key, relative path) pairs absent from the volume."""
    normalized_prefix = prefix.rstrip("/") + "/"
    existing = {path.strip("/") for path in volume_paths}
    result = []
    for key in sorted(s3_keys):
        if not key.startswith(normalized_prefix):
            continue
        relative = key[len(normalized_prefix):]
        if relative and relative not in existing:
            result.append((key, relative))
    return result


def list_volume_files(workspace: WorkspaceClient, root: str) -> set[str]:
    """List files recursively and return paths relative to root."""
    found = set()
    pending = [root.rstrip("/")]
    while pending:
        directory = pending.pop()
        try:
            entries = workspace.files.list_directory_contents(directory)
            for entry in entries:
                path = entry.path
                if getattr(entry, "is_directory", False):
                    pending.append(path)
                else:
                    found.add(path.removeprefix(root.rstrip("/") + "/"))
        except Exception as exc:
            raise RuntimeError(f"Unable to list volume directory {directory}: {exc}") from exc
    return found


def sync(s3_client, workspace: WorkspaceClient, bucket: str, volume_path: str) -> tuple[int, int]:
    response = s3_client.list_objects_v2(Bucket=bucket, Prefix=LANDING_PREFIX)
    objects = list(response.get("Contents", []))
    while response.get("IsTruncated"):
        response = s3_client.list_objects_v2(
            Bucket=bucket,
            Prefix=LANDING_PREFIX,
            ContinuationToken=response["NextContinuationToken"],
        )
        objects.extend(response.get("Contents", []))

    existing = list_volume_files(workspace, volume_path)
    missing = missing_files((item["Key"] for item in objects), existing)
    copied = 0
    for key, relative in missing:
        target = f"{volume_path.rstrip('/')}/{relative}"
        try:
            body = s3_client.get_object(Bucket=bucket, Key=key)["Body"]
            try:
                workspace.files.upload(target, io.BytesIO(body.read()), overwrite=False)
            finally:
                body.close()
        except Exception as exc:
            raise RuntimeError(f"Failed to copy s3://{bucket}/{key} to {target}: {exc}") from exc
        copied += 1

    skipped = len(objects) - copied
    print(f"Copied: {copied}; skipped: {skipped}")
    return copied, skipped


def main() -> None:
    bucket = os.environ.get("S3_BUCKET")
    if not bucket:
        raise RuntimeError("Set S3_BUCKET to the source S3 bucket")
    volume_path = os.environ.get("VOLUME_PATH", DEFAULT_VOLUME_PATH)
    region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
    s3_client = boto3.client("s3", region_name=region) if region else boto3.client("s3")
    workspace = WorkspaceClient()
    sync(s3_client, workspace, bucket, volume_path)


if __name__ == "__main__":
    main()
