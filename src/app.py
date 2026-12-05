"""Paradise Donut Company menu API.

Routes (behind API Gateway HTTP API):
  GET /stores               -> list of stores (Query on PK = "STORES")
  GET /items?store=<id>     -> one store's donuts (Query on PK = "STORE#<id>")

Table design (single table):
  PK = "STORES"        SK = "STORE#<id>"   -> store info (name, location, tagline)
  PK = "STORE#<id>"    SK = "ITEM#<id>"    -> one donut sold at that store
Every lookup is a Query on the partition key, never a Scan.
"""
import json
import os
import re
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
STORE_ID = re.compile(r"^[a-z0-9-]{1,40}$")
HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Cache-Control": "public, max-age=60",
}


def _plain(value):
    """DynamoDB returns numbers as Decimal; convert them for JSON."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def _response(status, body):
    return {"statusCode": status, "headers": HEADERS, "body": json.dumps(body)}


def _query_partition(pk, sk_prefix):
    items, kwargs = [], {
        "KeyConditionExpression": Key("PK").eq(pk) & Key("SK").begins_with(sk_prefix)
    }
    while True:
        page = TABLE.query(**kwargs)
        items.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def _strip_keys(item):
    return _plain({k: v for k, v in item.items() if k not in ("PK", "SK")})


def get_stores():
    stores = [_strip_keys(s) for s in _query_partition("STORES", "STORE#")]
    stores.sort(key=lambda s: s.get("sortOrder", 0))
    return _response(200, {"stores": stores})


def get_items(params):
    store = (params.get("store") or "").strip().lower()
    if not STORE_ID.match(store):
        return _response(400, {"error": "Add ?store=<store id>, for example ?store=provo"})
    items = [_strip_keys(i) for i in _query_partition(f"STORE#{store}", "ITEM#")]
    if not items:
        return _response(404, {"error": f"No store found with id '{store}'", "store": store})
    items.sort(key=lambda i: i.get("sortOrder", 0))
    return _response(200, {"store": store, "count": len(items), "items": items})


def handler(event, context):
    path = event.get("rawPath") or event.get("path") or ""
    params = event.get("queryStringParameters") or {}
    try:
        if path.endswith("/stores"):
            return get_stores()
        if path.endswith("/items"):
            return get_items(params)
        return _response(404, {"error": f"Unknown route {path}"})
    except Exception as exc:  # log the details to CloudWatch, return a clean error
        print(f"ERROR handling {path}: {exc!r}")
        return _response(500, {"error": "Something went wrong loading the menu."})
