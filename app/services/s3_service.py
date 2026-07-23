import asyncio
import uuid
from typing import cast

import aioboto3
from botocore.config import Config as BotoConfig

from app.core.config import settings

session = aioboto3.Session()


def _client_kwargs(public: bool = False) -> dict:
    kwargs: dict = dict(
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
    )
    endpoint = settings.S3_PUBLIC_ENDPOINT_URL if public else settings.S3_ENDPOINT_URL
    if endpoint:
        kwargs["endpoint_url"] = endpoint
        kwargs["config"] = BotoConfig(s3={"addressing_style": "path"})
    return kwargs


def build_object_key(owner_id: int, original_filename: str) -> str:
    """Unique object key in the bucket, to avoid filename collisions."""
    unique_suffix = uuid.uuid4().hex
    return f"users/{owner_id}/{unique_suffix}_{original_filename}"


async def ensure_bucket_exists(max_retries: int = 10, delay_seconds: float = 2.0) -> None:
    for attempt in range(1, max_retries + 1):
        try:
            async with session.client("s3", **_client_kwargs()) as s3:
                try:
                    await s3.head_bucket(Bucket=settings.S3_BUCKET_NAME)
                except Exception:
                    await s3.create_bucket(Bucket=settings.S3_BUCKET_NAME)
            return
        except Exception:
            if attempt == max_retries:
                raise
            await asyncio.sleep(delay_seconds)


async def upload_file(key: str, file_bytes: bytes, content_type: str) -> None:
    async with session.client("s3", **_client_kwargs()) as s3:
        await s3.put_object(
            Bucket=settings.S3_BUCKET_NAME,
            Key=key,
            Body=file_bytes,
            ContentType=content_type,
        )


async def get_presigned_download_url(key: str, filename: str, expires_in: int = 3600) -> str:
    async with session.client("s3", **_client_kwargs(public=True)) as s3:
        url = await s3.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": settings.S3_BUCKET_NAME,
                "Key": key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"',
            },
            ExpiresIn=expires_in,
        )
        return cast(str, url)


async def delete_file(key: str) -> None:
    async with session.client("s3", **_client_kwargs()) as s3:
        await s3.delete_object(Bucket=settings.S3_BUCKET_NAME, Key=key)
