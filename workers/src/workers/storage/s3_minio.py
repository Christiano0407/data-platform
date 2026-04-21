"""
workers/storage/s3_minio.py
  - Cliente MinIO para operaciones S3-compatible (upload, download, etc.)
"""

from typing import BinaryIO, Optional
from datetime import timedelta

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from workers.core.config import get_settings
from workers.core.logging import get_logger

log = get_logger(__name__)


class MinIOClient:
    """Cliente MinIO/S3 wrapper con operaciones comunes."""

    def __init__(self):
        settings = get_settings()
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.minio_endpoint,
            aws_access_key_id=settings.minio_access_key,
            aws_secret_access_key=settings.minio_secret_key,
            config=Config(signature_version="s3v4"),
        )
        self.buckets = {
            "raw": settings.minio_bucket_raw,
            "processed": settings.minio_bucket_processed,
            "images": settings.minio_bucket_images,
        }
        log.info("minio_client_initialized", endpoint=settings.minio_endpoint)

    def upload_file(
        self,
        bucket: str,
        key: str,
        file_obj: BinaryIO,
        content_type: str = "application/octet-stream",
    ) -> bool:
        """Upload file to MinIO. Returns True if successful."""
        try:
            bucket_name = self.buckets.get(bucket, bucket)
            self.client.upload_fileobj(
                file_obj,
                bucket_name,
                key,
                ExtraArgs={"ContentType": content_type},
            )
            log.info("file_uploaded", bucket=bucket_name, key=key)
            return True
        except ClientError as e:
            log.error("file_upload_failed", bucket=bucket, key=key, error=str(e))
            return False

    def download_file(self, bucket: str, key: str, file_obj: BinaryIO) -> bool:
        """Download file from MinIO. Returns True if successful."""
        try:
            bucket_name = self.buckets.get(bucket, bucket)
            self.client.download_fileobj(bucket_name, key, file_obj)
            log.info("file_downloaded", bucket=bucket_name, key=key)
            return True
        except ClientError as e:
            log.error("file_download_failed", bucket=bucket, key=key, error=str(e))
            return False

    def file_exists(self, bucket: str, key: str) -> bool:
        """Check if file exists in bucket."""
        try:
            bucket_name = self.buckets.get(bucket, bucket)
            self.client.head_object(Bucket=bucket_name, Key=key)
            return True
        except ClientError:
            return False

    def list_objects(self, bucket: str, prefix: str = "") -> list[str]:
        """List objects in bucket with optional prefix."""
        try:
            bucket_name = self.buckets.get(bucket, bucket)
            response = self.client.list_objects_v2(Bucket=bucket_name, Prefix=prefix)
            return [obj["Key"] for obj in response.get("Contents", [])]
        except ClientError as e:
            log.error("list_objects_failed", bucket=bucket, error=str(e))
            return []

    def delete_object(self, bucket: str, key: str) -> bool:
        """Delete object from bucket. Returns True if successful."""
        try:
            bucket_name = self.buckets.get(bucket, bucket)
            self.client.delete_object(Bucket=bucket_name, Key=key)
            log.info("file_deleted", bucket=bucket_name, key=key)
            return True
        except ClientError as e:
            log.error("file_delete_failed", bucket=bucket, key=key, error=str(e))
            return False


def get_minio_client() -> MinIOClient:
    """Factory function for MinIO client."""
    return MinIOClient()
