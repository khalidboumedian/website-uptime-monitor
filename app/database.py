import os
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError

TABLE_NAME = os.environ.get("DYNAMODB_TABLE", "UptimeChecks")
AWS_REGION = os.environ.get("AWS_REGION", "eu-central-1")
DYNAMODB_ENDPOINT = os.environ.get("DYNAMODB_ENDPOINT")


def get_dynamodb_resource():
    kwargs = {"region_name": AWS_REGION}
    if DYNAMODB_ENDPOINT:
        kwargs["endpoint_url"] = DYNAMODB_ENDPOINT
    return boto3.resource("dynamodb", **kwargs)


def init_table(max_retries=10, delay=2):
    dynamodb = get_dynamodb_resource()
    table = dynamodb.Table(TABLE_NAME)

    for attempt in range(1, max_retries + 1):
        try:
            try:
                table.load()
            except ClientError as err:
                if err.response["Error"]["Code"] == "ResourceNotFoundException":
                    try:
                        new_table = dynamodb.create_table(
                            TableName=TABLE_NAME,
                            KeySchema=[
                                {"AttributeName": "check_id", "KeyType": "HASH"}
                            ],
                            AttributeDefinitions=[
                                {"AttributeName": "check_id", "AttributeType": "S"}
                            ],
                            BillingMode="PAY_PER_REQUEST",
                        )
                        new_table.wait_until_exists()
                    except ClientError as create_err:
                        if create_err.response["Error"]["Code"] == "ResourceInUseException":
                            table.wait_until_exists()
                        else:
                            raise
                else:
                    raise
            return
        except EndpointConnectionError:
            if attempt == max_retries:
                raise
            print(
                f"DynamoDB noch nicht bereit (Versuch {attempt}/{max_retries}), "
                f"warte {delay}s...",
                flush=True,
            )
            time.sleep(delay)


def _convert_floats(value):
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _convert_floats(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_convert_floats(v) for v in value]
    return value


def save_result(result):
    dynamodb = get_dynamodb_resource()
    table = dynamodb.Table(TABLE_NAME)

    item = _convert_floats(dict(result))
    item.setdefault("check_id", str(uuid.uuid4()))
    item.setdefault("timestamp", datetime.now(timezone.utc).isoformat())

    table.put_item(Item=item)
    return item


def get_all_results():
    dynamodb = get_dynamodb_resource()
    table = dynamodb.Table(TABLE_NAME)

    response = table.scan()
    items = response.get("Items", [])

    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))

    items.sort(
        key=lambda x: str(x.get("timestamp") or x.get("checked_at") or ""),
        reverse=True,
    )
    return items
