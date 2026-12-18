"""Tests for AWS service wrappers (SNS, S3, DynamoDB backend selection) using mocks."""

from io import BytesIO
import json
from unittest.mock import MagicMock

from botocore.exceptions import ClientError

from config import Config
from database.db_manager import create_database_backend
from database.dynamodb_backend import DynamoDBBackend, _from_dynamo, _to_dynamo
from database.sqlite_backend import SQLiteBackend
from services.s3_service import S3Service
from services.sns_service import SNSService
from tests.conftest import login_as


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


def test_low_stock_and_out_of_stock_trigger_mocked_sns(app, client, db):
    """Verify stock hitting threshold or zero triggers mocked SNS without real AWS calls."""
    sns_service = app.extensions["sns"]
    sns_service.enabled = True
    sns_service.topic_arn = "arn:aws:sns:ap-southeast-2:123456789012:stylelane-alerts"
    mock_sns = MagicMock()
    mock_sns.publish.side_effect = [
        {"MessageId": "sns-low-001"},
        {"MessageId": "sns-out-002"},
        {"MessageId": "sns-trf-003"},
        {"MessageId": "sns-test-004"},
    ]
    sns_service._client = mock_sns

    login_as(client, "admin", "Admin@123")

    # 1. Adjust PRD-1001 in STR-NYC01 to exact min_stock_level (12) -> Low Stock Alert
    res_low = client.post(
        "/inventory/adjust",
        data={
            "store_id": "STR-NYC01",
            "product_id": "PRD-1001",
            "mode": "set",
            "quantity": "12",
            "movement_type": "sale",
            "reason": "Threshold test",
        },
        follow_redirects=True,
    )
    assert res_low.status_code == 200
    assert mock_sns.publish.call_count == 1
    call_kwargs = mock_sns.publish.call_args.kwargs
    assert call_kwargs["TopicArn"] == sns_service.topic_arn
    assert "Low Stock Alert" in call_kwargs["Subject"]
    msg_json = json.loads(call_kwargs["Message"])
    assert "12 units" in msg_json["email"]

    latest = db.list_notifications(limit=1)[0]
    assert latest["sns_sent"] is True
    assert latest["sns_message_id"] == "sns-low-001"

    # 2. Drop PRD-1001 in STR-NYC01 to 0 -> Out of Stock Alert
    res_out = client.post(
        "/inventory/adjust",
        data={
            "store_id": "STR-NYC01",
            "product_id": "PRD-1001",
            "mode": "set",
            "quantity": "0",
            "movement_type": "sale",
            "reason": "Sold out",
        },
        follow_redirects=True,
    )
    assert res_out.status_code == 200
    assert mock_sns.publish.call_count == 2
    assert "Out of Stock" in mock_sns.publish.call_args.kwargs["Subject"]

    # 3. Transfer stock from STR-NYC01 (PRD-1003 has 32, min=15) dropping it to 14 -> Low Stock
    res_trf = client.post(
        "/stores/transfer",
        data={
            "from_store_id": "STR-NYC01",
            "to_store_id": "STR-LA02",
            "product_id": "PRD-1003",
            "quantity": "18",
            "reason": "Rebalance",
        },
        follow_redirects=True,
    )
    assert res_trf.status_code == 200
    assert mock_sns.publish.call_count == 3
    assert "Low Stock Alert" in mock_sns.publish.call_args.kwargs["Subject"]

    # 4. Admin test-sns endpoint
    res_test = client.post("/notifications/test-sns", follow_redirects=True)
    assert res_test.status_code == 200
    assert mock_sns.publish.call_count == 4
    assert b"sns-test-004" in res_test.data


def test_sns_client_error_is_handled_gracefully(app, client, db):
    """Verify AWS ClientError logs locally without crashing stock adjustments."""
    sns_service = app.extensions["sns"]
    sns_service.enabled = True
    sns_service.topic_arn = "arn:aws:sns:ap-southeast-2:123456789012:stylelane-alerts"
    mock_sns = MagicMock()
    mock_sns.publish.side_effect = ClientError(
        {"Error": {"Code": "AuthorizationError", "Message": "AccessDenied"}},
        "Publish",
    )
    sns_service._client = mock_sns

    login_as(client, "admin", "Admin@123")
    res = client.post(
        "/inventory/adjust",
        data={
            "store_id": "STR-NYC01",
            "product_id": "PRD-1001",
            "mode": "set",
            "quantity": "3",
            "movement_type": "sale",
            "reason": "Error resilience check",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert db.get_inventory_item("STR-NYC01", "PRD-1001")["quantity"] == 3
    latest = db.list_notifications(limit=1)[0]
    assert latest["sns_sent"] is False
    assert latest["sns_message_id"] == ""
