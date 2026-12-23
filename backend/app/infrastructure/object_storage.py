"""Private S3-compatible object storage for grievance evidence."""
from functools import lru_cache

import boto3
from botocore.config import Config
from fastapi import HTTPException

from backend.app.core.config import settings


@lru_cache
def client():
    if not all((settings.object_storage_endpoint, settings.object_storage_bucket,
                settings.object_storage_access_key, settings.object_storage_secret_key)):
        raise HTTPException(503, "Private evidence storage is not configured")
    return boto3.client(
        "s3",
        endpoint_url=settings.object_storage_endpoint,
        region_name=settings.object_storage_region,
        aws_access_key_id=settings.object_storage_access_key,
        aws_secret_access_key=settings.object_storage_secret_key,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                      retries={"max_attempts": 3, "mode": "standard"}),
    )


def bucket() -> str:
    if not settings.object_storage_bucket:
        raise HTTPException(503, "Private evidence storage is not configured")
    return settings.object_storage_bucket


def create_multipart(key: str, content_type: str, sha256_hash: str, owner: str) -> str:
    result = client().create_multipart_upload(
        Bucket=bucket(), Key=key, ContentType=content_type,
        Metadata={"sha256": sha256_hash, "owner": owner},
        ServerSideEncryption="AES256",
    )
    return result["UploadId"]


def part_url(key: str, upload_id: str, part_number: int) -> str:
    return client().generate_presigned_url(
        "upload_part",
        Params={"Bucket": bucket(), "Key": key, "UploadId": upload_id,
                "PartNumber": part_number},
        ExpiresIn=settings.object_storage_presign_seconds,
        HttpMethod="PUT",
    )


def list_parts(key: str, upload_id: str) -> list[dict]:
    parts = []
    marker = 0
    while True:
        result = client().list_parts(
            Bucket=bucket(), Key=key, UploadId=upload_id,
            PartNumberMarker=marker,
        )
        parts.extend({"part_number": p["PartNumber"], "etag": p["ETag"],
                      "size": p["Size"]} for p in result.get("Parts", []))
        if not result.get("IsTruncated"):
            return parts
        marker = result["NextPartNumberMarker"]


def complete_multipart(key: str, upload_id: str, parts: list[dict]) -> dict:
    return client().complete_multipart_upload(
        Bucket=bucket(), Key=key, UploadId=upload_id,
        MultipartUpload={"Parts": [
            {"PartNumber": p["part_number"], "ETag": p["etag"]} for p in parts
        ]},
    )


def head_object(key: str) -> dict:
    return client().head_object(Bucket=bucket(), Key=key)


def abort_multipart(key: str, upload_id: str) -> None:
    client().abort_multipart_upload(Bucket=bucket(), Key=key, UploadId=upload_id)


def download_url(key: str) -> str:
    return client().generate_presigned_url(
        "get_object", Params={"Bucket": bucket(), "Key": key},
        ExpiresIn=settings.object_storage_presign_seconds,
    )


def read_object(key: str) -> bytes:
    response = client().get_object(Bucket=bucket(), Key=key)
    try:
        return response["Body"].read(15 * 1024 * 1024 + 1)
    finally:
        response["Body"].close()


def replace_with_sanitized_image(key: str, body: bytes, original_hash: str, sanitized_hash: str) -> None:
    client().put_object(Bucket=bucket(), Key=key, Body=body,
                        ContentType="image/jpeg", ServerSideEncryption="AES256",
                        Metadata={"sha256": sanitized_hash, "original-sha256": original_hash})


def head_if_exists(key: str) -> dict | None:
    from botocore.exceptions import ClientError
    try:
        return head_object(key)
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in {"404", "NoSuchKey", "NotFound"}:
            return None
        raise
