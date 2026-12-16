"""Tests for AWS service wrappers (SNS, S3, DynamoDB backend selection) using mocks."""

from io import BytesIO
from unittest.mock import MagicMock

from config import Config
from database.db_manager import create_database_backend
from database.dynamodb_backend import DynamoDBBackend, _from_dynamo, _to_dynamo
from database.sqlite_backend import SQLiteBackend
from services.s3_service import S3Service
from services.sns_service import SNSService


def test_database_backend_factory_selects_sqlite_or_dynamodb():
    class SQLiteCfg(Config):
        DB_BACKEND = "sqlite"

    class DynamoCfg(Config):
        DB_BACKEND = "dynamodb"
        AWS_REGION = "us-east-1"

    assert isinstance(create_database_backend(SQLiteCfg), SQLiteBackend)
    assert isinstance(create_database_backend(DynamoCfg), DynamoDBBackend)


def test_dynamo_decimal_roundtrip():
    raw = {"price": 199.95, "qty": 12, "nested": {"discount": 10.5}}
    encoded = _to_dynamo(raw)
    decoded = _from_dynamo(encoded)
    assert decoded["price"] == 199.95
    assert decoded["qty"] == 12
    assert decoded["nested"]["discount"] == 10.5


def test_sns_service_publishes_when_enabled():
    class SNSCfg(Config):
        SNS_ENABLED = True
        SNS_TOPIC_ARN = "arn:aws:sns:us-east-1:123456789012:stylelane-alerts"

    service = SNSService(SNSCfg)
    mock_client = MagicMock()
    mock_client.publish.return_value = {"MessageId": "msg-abc-123"}
    service._client = mock_client

    result = service.publish_alert("Low Stock", "SKU SL-001 is low")
    assert result["sns_sent"] is True
    assert result["message_id"] == "msg-abc-123"
    mock_client.publish.assert_called_once()


def test_s3_service_local_fallback_and_s3_mock(tmp_path):
    class LocalCfg(Config):
        S3_ENABLED = False
        UPLOAD_FOLDER = str(tmp_path)

    s3_local = S3Service(LocalCfg)
    mock_file = MagicMock()
    mock_file.filename = "coat.png"
    mock_file.stream = BytesIO(b"fake-png-bytes")
    mock_file.save = lambda path: open(path, "wb").write(b"fake-png-bytes")

    local_url = s3_local.upload_product_image(mock_file)
    assert local_url.startswith("/static/images/uploads/")

    class CloudCfg(Config):
        S3_ENABLED = True
        S3_BUCKET_NAME = "stylelane-assets"
        AWS_REGION = "us-east-1"

    s3_cloud = S3Service(CloudCfg)
    mock_s3_client = MagicMock()
    s3_cloud._client = mock_s3_client
    mock_file2 = MagicMock()
    mock_file2.filename = "dress.jpg"
    mock_file2.mimetype = "image/jpeg"
    mock_file2.stream = BytesIO(b"fake-jpg-bytes")

    cloud_url = s3_cloud.upload_product_image(mock_file2)
    assert cloud_url.startswith("https://stylelane-assets.s3.us-east-1.amazonaws.com/products/")
    mock_s3_client.upload_fileobj.assert_called_once()
