"""Optional Amazon S3 product image upload service with local static fallback."""

import logging
import os
import uuid

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from werkzeug.utils import secure_filename

logger = logging.getLogger(__name__)


class S3Service:
    """Handles product image uploads to Amazon S3 or local static/images/uploads."""

    def __init__(self, config):
        self.enabled = bool(getattr(config, "S3_ENABLED", False))
        self.bucket_name = getattr(config, "S3_BUCKET_NAME", "") or ""
        self.region = getattr(config, "AWS_REGION", "us-east-1")
        self.aws_access_key_id = getattr(config, "AWS_ACCESS_KEY_ID", None)
        self.aws_secret_access_key = getattr(config, "AWS_SECRET_ACCESS_KEY", None)
        self.upload_folder = getattr(config, "UPLOAD_FOLDER", "static/images/uploads")
        self.allowed_extensions = getattr(
            config, "ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp", "gif"}
        )
        self._client = None

    def _get_client(self):
        if self._client is None:
            kwargs = {"region_name": self.region}
            if self.aws_access_key_id and self.aws_secret_access_key:
                kwargs["aws_access_key_id"] = self.aws_access_key_id
                kwargs["aws_secret_access_key"] = self.aws_secret_access_key
            self._client = boto3.client("s3", **kwargs)
        return self._client

    def is_allowed_file(self, filename: str) -> bool:
        return (
            "." in filename
            and filename.rsplit(".", 1)[1].lower() in self.allowed_extensions
        )

    def upload_product_image(self, file_storage) -> str:
        """Save uploaded image to S3 (if enabled) or local uploads folder, returning URL."""
        if not file_storage or not file_storage.filename:
            return ""
        if not self.is_allowed_file(file_storage.filename):
            raise ValueError(
                "Unsupported image format. Please upload PNG, JPG, JPEG, WEBP, or GIF."
            )

        clean_name = secure_filename(file_storage.filename)
        unique_name = f"{uuid.uuid4().hex[:10]}_{clean_name}"

        if self.enabled and self.bucket_name:
            try:
                client = self._get_client()
                key = f"products/{unique_name}"
                file_storage.stream.seek(0)
                client.upload_fileobj(
                    file_storage.stream,
                    self.bucket_name,
                    key,
                    ExtraArgs={"ContentType": file_storage.mimetype or "image/jpeg"},
                )
                return f"https://{self.bucket_name}.s3.{self.region}.amazonaws.com/{key}"
            except (BotoCoreError, ClientError) as exc:
                logger.warning("S3 upload failed, falling back to local storage: %s", exc)

        os.makedirs(self.upload_folder, exist_ok=True)
        local_path = os.path.join(self.upload_folder, unique_name)
        file_storage.stream.seek(0)
        file_storage.save(local_path)
        return f"/static/images/uploads/{unique_name}"
