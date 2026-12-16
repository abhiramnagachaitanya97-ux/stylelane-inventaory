"""Helper script to provision Amazon DynamoDB tables and seed initial StyleLane data."""

from config import Config
from database.db_manager import seed_initial_data
from database.dynamodb_backend import DynamoDBBackend


def main() -> None:
    print(f"Provisioning StyleLane DynamoDB tables in region {Config.AWS_REGION}...")
    backend = DynamoDBBackend(
        region_name=Config.AWS_REGION,
        table_prefix=Config.DYNAMODB_TABLE_PREFIX,
        aws_access_key_id=Config.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=Config.AWS_SECRET_ACCESS_KEY,
        endpoint_url=Config.DYNAMODB_ENDPOINT_URL,
    )
    backend.init_db()
    seed_initial_data(backend)
    print("DynamoDB tables verified and initial data seeded successfully.")


if __name__ == "__main__":
    main()
