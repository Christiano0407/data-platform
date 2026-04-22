"""
workers/storage/s3.py
    - Cliente MinIO/S3 encapsulado | Storage s3 (Objects / dicts) & Docker.
    - Toda la lógica para DB Storage s3 - MiniO [Usa AWS s3]
    - Boto 3 & MiniO [AWS s3] - [Boto3 es el SDK (Kit de Desarrollo de Software) oficial de AWS para Python. Permite a los desarrolladores interactuar programáticamente con más de 200 servicios de Amazon Web Services, como Amazon S3,]
"""  # noqa: E501

from pathlib import Path

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

from workers.core.config import get_settings
from workers.core.logging import get_logger
from workers.utils.exceptions import StorageError

log = get_logger(__name__)
_client = None


def get_client():
    """Cliente boto3 singleton configurado para MinIO."""
    global _client
    if _client is None:
        s = get_settings()
        _client = boto3.client(
            "s3",
            endpoint_url=s.minio_endpoint,
            aws_access_key_id=s.minio_access_key,
            aws_secret_access_key=s.minio_secret_key,
            config=BotoConfig(
                signature_version="s3v4",
                retries={"max_attempts": 3, "mode": "adaptive"},
            ),
            region_name="us-east-1",
        )
    return _client


def upload_file(local_path: str | Path, bucket: str, s3_key: str) -> str:
    """
        Sube un archivo local a S3/MinIO.
        Retorna la s3_key del objeto subido.
        Lanza StorageError en caso de fallo.
    """
    path = Path(local_path)
    if not path.exists():
        raise StorageError(f"Archivo no encontrado: {path}")

    try:
        get_client().upload_file(str(path), bucket, s3_key)
        log.info("s3.upload_ok", bucket=bucket, key=s3_key, size_bytes=path.stat().st_size)
        return s3_key
    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]
        raise StorageError(f"Upload fallido [{error_code}]: {bucket}/{s3_key}") from exc


def download_file(bucket: str, s3_key: str, local_path: str | Path) -> Path:
    """Descarga un objeto de S3/MinIO al disco. Retorna el Path local."""
    path = Path(local_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        get_client().download_file(bucket, s3_key, str(path))
        log.info("s3.download_ok", bucket=bucket, key=s3_key)
        return path
    except ClientError as exc:
        raise StorageError(f"Download fallido: {bucket}/{s3_key}") from exc


def ensure_bucket(bucket: str) -> None:
    """Crea el bucket si no existe. Idempotente."""
    client = get_client()
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "404":
            client.create_bucket(Bucket=bucket)
            log.info("s3.bucket_created", bucket=bucket)
        else:
            raise StorageError(f"Error verificando bucket '{bucket}'") from exc


def object_exists(bucket: str, s3_key: str) -> bool:
    """Retorna True si el objeto existe en S3/MinIO."""
    try:
        get_client().head_object(Bucket=bucket, Key=s3_key)
        return True
    except ClientError:
        return False
