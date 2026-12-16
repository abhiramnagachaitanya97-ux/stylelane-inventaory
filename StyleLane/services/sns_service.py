"""Amazon SNS notification service with safe local fallback."""

import json
import logging
from typing import Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)


class SNSService:
    """Publishes retail stock and shipment alerts to Amazon SNS when enabled."""

    def __init__(self, config):
        self.enabled = bool(getattr(config, "SNS_ENABLED", False))
        self.topic_arn = getattr(config, "SNS_TOPIC_ARN", "") or ""
        self.region = getattr(config, "AWS_REGION", "us-east-1")
        self.aws_access_key_id = getattr(config, "AWS_ACCESS_KEY_ID", None)
        self.aws_secret_access_key = getattr(config, "AWS_SECRET_ACCESS_KEY", None)
        self._client = None

    def _get_client(self):
        if self._client is None:
            kwargs = {"region_name": self.region}
            if self.aws_access_key_id and self.aws_secret_access_key:
                kwargs["aws_access_key_id"] = self.aws_access_key_id
                kwargs["aws_secret_access_key"] = self.aws_secret_access_key
            self._client = boto3.client("sns", **kwargs)
        return self._client

    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.topic_arn)

    def publish_alert(
        self, subject: str, message: str, attributes: Optional[dict] = None
    ) -> dict:
        """Publish a message to Amazon SNS or simulate locally if disabled."""
        if not self.is_configured:
            return {
                "sns_sent": False,
                "message_id": "",
                "status": "Local mode (SNS_ENABLED is false or SNS_TOPIC_ARN unset)",
            }

        try:
            client = self._get_client()
            payload = {
                "default": message,
                "email": message,
                "sqs": json.dumps({"subject": subject, "message": message, "meta": attributes or {}}),
            }
            response = client.publish(
                TopicArn=self.topic_arn,
                Subject=subject[:100],
                Message=json.dumps(payload),
                MessageStructure="json",
            )
            return {
                "sns_sent": True,
                "message_id": response.get("MessageId", ""),
                "status": "Published to Amazon SNS",
            }
        except (BotoCoreError, ClientError) as exc:
            logger.warning("Failed to publish SNS alert: %s", exc)
            return {
                "sns_sent": False,
                "message_id": "",
                "status": f"SNS error: {exc}",
            }
