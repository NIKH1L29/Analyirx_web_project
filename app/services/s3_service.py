"""
Optional S3 storage for raw uploads.

On ECS Fargate you'd typically attach an IAM task role instead of hard-coding
keys — leave AWS_ACCESS_KEY_ID empty in production and boto3 picks up the role.
"""

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings, get_settings
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)


class S3StorageService:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        session_kwargs: dict = {"region_name": self._settings.aws_region}

        # Only pass explicit keys in local dev; ECS uses IAM role
        if self._settings.aws_access_key_id and self._settings.aws_secret_access_key:
            session_kwargs["aws_access_key_id"] = self._settings.aws_access_key_id
            session_kwargs["aws_secret_access_key"] = self._settings.aws_secret_access_key

        self._client = boto3.client("s3", **session_kwargs)

    def upload_text(self, key: str, content: str, content_type: str = "text/plain") -> str:
        """Store raw document text in S3 and return the full object key."""
        if not self._settings.s3_bucket_name:
            raise ExternalServiceError("S3 is not configured.")

        full_key = f"{self._settings.s3_document_prefix}{key}"

        try:
            self._client.put_object(
                Bucket=self._settings.s3_bucket_name,
                Key=full_key,
                Body=content.encode("utf-8"),
                ContentType=content_type,
            )
            logger.info("Uploaded %s to s3://%s", full_key, self._settings.s3_bucket_name)
            return full_key
        except (ClientError, BotoCoreError) as exc:
            logger.exception("S3 upload failed for key %s", full_key)
            raise ExternalServiceError("Failed to upload document to S3.") from exc
