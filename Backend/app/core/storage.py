"""Private object storage (S3 API). Works with AWS S3 and S3-compatible servers."""

import asyncio
import logging
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, EndpointConnectionError

from app.core.config import settings

logger = logging.getLogger(__name__)


class ObjectStorage:
    def __init__(self) -> None:
        secret = settings.aws_secret_access_key
        self.bucket = settings.s3_bucket
        # boto3 clients are thread-safe; calls run in a worker thread so they don't block the event loop.
        self._client = boto3.client(
            "s3",
            region_name=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url or None,
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=secret.get_secret_value() if secret else None,
            config=Config(
                signature_version="s3v4",
                retries={"max_attempts": 4, "mode": "standard"},
                # Custom endpoints (local servers) need path-style URLs.
                s3={"addressing_style": "path" if settings.s3_endpoint_url else "auto"},
            ),
        )

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        extra = {"ContentType": content_type}
        if settings.s3_server_side_encryption:
            extra["ServerSideEncryption"] = settings.s3_server_side_encryption
        await asyncio.to_thread(self._client.put_object, Bucket=self.bucket, Key=key, Body=data, **extra)

    async def get(self, key: str) -> bytes:
        response = await asyncio.to_thread(self._client.get_object, Bucket=self.bucket, Key=key)
        return await asyncio.to_thread(response["Body"].read)

    async def exists(self, key: str) -> bool:
        try:
            await asyncio.to_thread(self._client.head_object, Bucket=self.bucket, Key=key)
            return True
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=self.bucket, Key=key)

    async def ensure_bucket(self, attempts: int = 30) -> None:
        """Creates the bucket if missing (local development). Waits for the server to come up."""
        for attempt in range(attempts):
            try:
                await asyncio.to_thread(self._client.head_bucket, Bucket=self.bucket)
                return
            except ClientError as e:
                if e.response.get("Error", {}).get("Code") in ("404", "NoSuchBucket", "NotFound"):
                    await asyncio.to_thread(self._client.create_bucket, Bucket=self.bucket)
                    logger.info("Created storage bucket %s", self.bucket)
                    return
                raise
            except EndpointConnectionError:
                if attempt == attempts - 1:
                    raise
                await asyncio.sleep(1)


@lru_cache
def get_storage() -> ObjectStorage:
    return ObjectStorage()
