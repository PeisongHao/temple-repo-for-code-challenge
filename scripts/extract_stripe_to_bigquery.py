import os
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import stripe
from dotenv import load_dotenv, find_dotenv
from google.cloud import bigquery
from google.api_core.exceptions import NotFound


# ============================================================
# Environment
# ============================================================

env_path = find_dotenv()
load_dotenv(env_path, override=True)
SUBSCRIPTION_CLOCK_CONTEXT = {}
STRIPE_SECRET_KEY = (os.getenv("STRIPE_SECRET_KEY") or "").strip()
GCP_PROJECT_ID = (os.getenv("GCP_PROJECT_ID") or "").strip()
BIGQUERY_DATASET = (os.getenv("BIGQUERY_DATASET") or "stripe_mrr").strip()

# Since we are loading all subscriptions in this Stripe test account,
# we use a fixed load batch id.
LOAD_BATCH_ID = "all_account_subscriptions"

if not STRIPE_SECRET_KEY:
    raise RuntimeError("Missing STRIPE_SECRET_KEY in .env")

if not GCP_PROJECT_ID:
    raise RuntimeError("Missing GCP_PROJECT_ID in .env")

stripe.api_key = STRIPE_SECRET_KEY


# ============================================================
# BigQuery table names
# ============================================================

SUBSCRIPTIONS_TABLE = "stripe_subscriptions_raw"
SUBSCRIPTION_ITEMS_TABLE = "stripe_subscription_items_raw"


# ============================================================
# Helpers
# ============================================================

def unix_to_iso(ts: Optional[int]) -> Optional[str]:
    if ts is None:
        return None

    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def safe_metadata(obj: Any) -> Dict[str, Any]:
    metadata = getattr(obj, "metadata", None)

    if not metadata:
        return {}

    try:
        if hasattr(metadata, "to_dict_recursive"):
            return metadata.to_dict_recursive()

        return dict(metadata)

    except Exception:
        return {}


def get_nested(obj: Any, attr: str, default=None):
    if obj is None:
        return default

    return getattr(obj, attr, default)


def to_json_string(obj: Any) -> str:
    try:
        if hasattr(obj, "to_dict_recursive"):
            return json.dumps(obj.to_dict_recursive(), default=str)

        return json.dumps(obj, default=str)

    except Exception:
        return json.dumps({"error": "failed_to_serialize"}, default=str)


def extract_id(value: Any) -> Optional[str]:
    """
    Stripe fields can be either a string ID or an expanded object.
    This helper returns the ID safely.
    """
    if value is None:
        return None

    if isinstance(value, str):
        return value

    return getattr(value, "id", None)

def parse_simulated_month_from_clock_name(clock_name: str):
    """
    Example:
    mrr-dashboard-run-fd52e858-m6-b18 -> 6
    """
    if not clock_name:
        return None

    match = re.search(r"-m(\d+)-b\d+", clock_name)

    if not match:
        return None

    return int(match.group(1))

# ============================================================
# BigQuery setup
# ============================================================

def get_bigquery_client() -> bigquery.Client:
    return bigquery.Client(project=GCP_PROJECT_ID)


def ensure_dataset(client: bigquery.Client):
    dataset_id = f"{GCP_PROJECT_ID}.{BIGQUERY_DATASET}"

    try:
        client.get_dataset(dataset_id)
        print(f"Dataset exists: {dataset_id}")

    except NotFound:
        dataset = bigquery.Dataset(dataset_id)
        dataset.location = "US"
        client.create_dataset(dataset)
        print(f"Created dataset: {dataset_id}")


def create_table_if_missing(
    client: bigquery.Client,
    table_id: str,
    schema: List[bigquery.SchemaField],
):
    try:
        client.get_table(table_id)
        print(f"Table exists: {table_id}")

    except NotFound:
        table = bigquery.Table(table_id, schema=schema)
        client.create_table(table)
        print(f"Created table: {table_id}")


def ensure_subscriptions_table(client: bigquery.Client):
    table_id = f"{GCP_PROJECT_ID}.{BIGQUERY_DATASET}.{SUBSCRIPTIONS_TABLE}"

    schema = [
        bigquery.SchemaField("load_batch_id", "STRING"),
        bigquery.SchemaField("run_id", "STRING"),
        bigquery.SchemaField("subscription_id", "STRING"),
        bigquery.SchemaField("customer_id", "STRING"),
        bigquery.SchemaField("status", "STRING"),
        bigquery.SchemaField("collection_method", "STRING"),
        bigquery.SchemaField("created_at", "TIMESTAMP"),
        bigquery.SchemaField("current_period_start", "TIMESTAMP"),
        bigquery.SchemaField("current_period_end", "TIMESTAMP"),
        bigquery.SchemaField("cancel_at", "TIMESTAMP"),
        bigquery.SchemaField("canceled_at", "TIMESTAMP"),
        bigquery.SchemaField("ended_at", "TIMESTAMP"),
        bigquery.SchemaField("test_clock_id", "STRING"),
        bigquery.SchemaField("simulated_month", "INTEGER"),
        bigquery.SchemaField("target_status", "STRING"),
        bigquery.SchemaField("loaded_at", "TIMESTAMP"),
        bigquery.SchemaField("raw_json", "STRING"),
    ]

    create_table_if_missing(client, table_id, schema)


def ensure_subscription_items_table(client: bigquery.Client):
    table_id = f"{GCP_PROJECT_ID}.{BIGQUERY_DATASET}.{SUBSCRIPTION_ITEMS_TABLE}"

    schema = [
        bigquery.SchemaField("load_batch_id", "STRING"),
        bigquery.SchemaField("run_id", "STRING"),
        bigquery.SchemaField("subscription_id", "STRING"),
        bigquery.SchemaField("subscription_item_id", "STRING"),
        bigquery.SchemaField("customer_id", "STRING"),
        bigquery.SchemaField("price_id", "STRING"),
        bigquery.SchemaField("product_id", "STRING"),
        bigquery.SchemaField("currency", "STRING"),
        bigquery.SchemaField("unit_amount", "INTEGER"),
        bigquery.SchemaField("interval", "STRING"),
        bigquery.SchemaField("interval_count", "INTEGER"),
        bigquery.SchemaField("quantity", "INTEGER"),
        bigquery.SchemaField("created_at", "TIMESTAMP"),
        bigquery.SchemaField("simulated_month", "INTEGER"),
        bigquery.SchemaField("target_status", "STRING"),
        bigquery.SchemaField("loaded_at", "TIMESTAMP"),
        bigquery.SchemaField("raw_json", "STRING"),
    ]

    create_table_if_missing(client, table_id, schema)


def load_json_rows(
    client: bigquery.Client,
    table_name: str,
    rows: List[Dict[str, Any]],
):
    if not rows:
        print(f"No rows to load into {table_name}")
        return

    table_id = f"{GCP_PROJECT_ID}.{BIGQUERY_DATASET}.{table_name}"

    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
    )

    job = client.load_table_from_json(
        rows,
        table_id,
        job_config=job_config,
    )

    job.result()

    print(f"Loaded {len(rows)} rows into {table_id}")


# ============================================================
# Stripe extraction
# ============================================================
def fetch_test_clocks() -> List[Any]:
    """
    Fetch all Test Clocks in this Stripe test account.
    """
    clocks = []

    print("Fetching test clocks...")

    test_clocks = stripe.test_helpers.TestClock.list(limit=100)

    for clock in test_clocks.auto_paging_iter():
        clocks.append(clock)

    print(f"Test clocks found: {len(clocks)}")

    return clocks


def fetch_subscriptions_from_test_clocks(test_clocks: List[Any]) -> Dict[str, Any]:
    """
    Fetch subscriptions under each Test Clock.

    This is necessary because subscriptions/customers attached to Test Clocks
    may not appear in normal global list calls.
    """
    subscriptions_by_id = {}
    before_dedupe_count = 0

    print("Fetching subscriptions from Test Clocks...")

    for index, clock in enumerate(test_clocks, start=1):
        print(f"Scanning test clock {index}/{len(test_clocks)}: {clock.id} | {clock.name}")

        subscriptions = stripe.Subscription.list(
            test_clock=clock.id,
            status="all",
            limit=100,
            expand=["data.items.data.price"],
        )

        for sub in subscriptions.auto_paging_iter():
            before_dedupe_count += 1
            subscriptions_by_id[sub.id] = sub

    print(f"Subscriptions from Test Clocks before de-dupe: {before_dedupe_count}")
    print(f"Unique subscriptions from Test Clocks: {len(subscriptions_by_id)}")

    return subscriptions_by_id


def fetch_subscriptions_from_test_clocks_only() -> List[Any]:
    """
    Fetch subscriptions only from Test Clocks.
    This matches our generated test data, because all customers were created
    with a Test Clock.
    """
    subscriptions_by_id = {}

    test_clocks = fetch_test_clocks()

    print("Fetching subscriptions from Test Clocks...")

    before_dedupe_count = 0

    for index, clock in enumerate(test_clocks, start=1):
        print(f"Scanning test clock {index}/{len(test_clocks)}: {clock.id} | {clock.name}")

        subscriptions = stripe.Subscription.list(
            test_clock=clock.id,
            status="all",
            limit=100,
            expand=["data.items.data.price"],
        )

        for sub in subscriptions.auto_paging_iter():
            before_dedupe_count += 1
            subscriptions_by_id[sub.id] = sub

            SUBSCRIPTION_CLOCK_CONTEXT[sub.id] = {
                "test_clock_id": clock.id,
                "test_clock_name": clock.name,
                "simulated_month": parse_simulated_month_from_clock_name(clock.name),
            }

    print(f"Subscriptions from Test Clocks before de-dupe: {before_dedupe_count}")
    print(f"Unique subscriptions from Test Clocks: {len(subscriptions_by_id)}")

    return list(subscriptions_by_id.values())


# ============================================================
# Row builders
# ============================================================

def build_subscription_row(sub: Any) -> Dict[str, Any]:
    metadata = safe_metadata(sub)
    now = datetime.now(timezone.utc).isoformat()

    clock_context = SUBSCRIPTION_CLOCK_CONTEXT.get(sub.id, {})

    test_clock_id = (
        extract_id(get_nested(sub, "test_clock", None))
        or clock_context.get("test_clock_id")
    )

    simulated_month = None

    if metadata.get("simulated_month"):
        try:
            simulated_month = int(metadata.get("simulated_month"))
        except Exception:
            simulated_month = None

    if simulated_month is None:
        simulated_month = clock_context.get("simulated_month")

    return {
        "load_batch_id": LOAD_BATCH_ID,
        "run_id": metadata.get("run_id"),
        "subscription_id": sub.id,
        "customer_id": extract_id(get_nested(sub, "customer", None)),
        "status": get_nested(sub, "status", None),
        "collection_method": get_nested(sub, "collection_method", None),
        "created_at": unix_to_iso(get_nested(sub, "created", None)),
        "current_period_start": unix_to_iso(get_nested(sub, "current_period_start", None)),
        "current_period_end": unix_to_iso(get_nested(sub, "current_period_end", None)),
        "cancel_at": unix_to_iso(get_nested(sub, "cancel_at", None)),
        "canceled_at": unix_to_iso(get_nested(sub, "canceled_at", None)),
        "ended_at": unix_to_iso(get_nested(sub, "ended_at", None)),
        "test_clock_id": test_clock_id,
        "simulated_month": simulated_month,
        "target_status": metadata.get("target_status"),
        "loaded_at": now,
        "raw_json": to_json_string(sub),
    }


def build_subscription_item_rows(sub: Any) -> List[Dict[str, Any]]:
    metadata = safe_metadata(sub)
    now = datetime.now(timezone.utc).isoformat()

    clock_context = SUBSCRIPTION_CLOCK_CONTEXT.get(sub.id, {})

    simulated_month = None

    if metadata.get("simulated_month"):
        try:
            simulated_month = int(metadata.get("simulated_month"))
        except Exception:
            simulated_month = None

    if simulated_month is None:
        simulated_month = clock_context.get("simulated_month")

    rows = []

    items = get_nested(sub, "items", None)

    if not items:
        return rows

    customer_id = extract_id(get_nested(sub, "customer", None))

    for item in items.data:
        price = get_nested(item, "price", None)
        recurring = get_nested(price, "recurring", None) if price else None

        row = {
            "load_batch_id": LOAD_BATCH_ID,
            "run_id": metadata.get("run_id"),
            "subscription_id": sub.id,
            "subscription_item_id": get_nested(item, "id", None),
            "customer_id": customer_id,
            "price_id": get_nested(price, "id", None) if price else None,
            "product_id": extract_id(get_nested(price, "product", None)) if price else None,
            "currency": get_nested(price, "currency", None) if price else None,
            "unit_amount": get_nested(price, "unit_amount", None) if price else None,
            "interval": get_nested(recurring, "interval", None) if recurring else None,
            "interval_count": get_nested(recurring, "interval_count", None) if recurring else None,
            "quantity": get_nested(item, "quantity", 1),
            "created_at": unix_to_iso(get_nested(item, "created", None)),
            "simulated_month": simulated_month,
            "target_status": metadata.get("target_status"),
            "loaded_at": now,
            "raw_json": to_json_string(item),
        }

        rows.append(row)

    return rows


# ============================================================
# Diagnostics
# ============================================================

def print_status_summary(subscriptions: List[Any]):
    status_counts = {}

    for sub in subscriptions:
        status = get_nested(sub, "status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1

    print("Subscription status counts:")
    print(status_counts)


# ============================================================
# Main
# ============================================================

def main():
    print("=" * 90)
    print("Stripe → BigQuery ETL")
    print("=" * 90)
    print(f"Found .env at: {env_path}")
    print(f"Stripe key prefix: {STRIPE_SECRET_KEY[:16]}...")
    print(f"GCP_PROJECT_ID: {GCP_PROJECT_ID}")
    print(f"BIGQUERY_DATASET: {BIGQUERY_DATASET}")
    print(f"LOAD_BATCH_ID: {LOAD_BATCH_ID}")
    print("=" * 90)

    client = get_bigquery_client()

    ensure_dataset(client)
    ensure_subscriptions_table(client)
    ensure_subscription_items_table(client)

    subscriptions = fetch_subscriptions_from_test_clocks_only()

    print_status_summary(subscriptions)

    subscription_rows = []
    subscription_item_rows = []

    for sub in subscriptions:
        subscription_rows.append(build_subscription_row(sub))
        subscription_item_rows.extend(build_subscription_item_rows(sub))

    print(f"Prepared subscription rows: {len(subscription_rows)}")
    print(f"Prepared subscription item rows: {len(subscription_item_rows)}")

    # Do NOT run DELETE because your GCP project has no billing enabled.
    # If you need a clean reload, manually delete the two BigQuery tables first:
    # - stripe_subscriptions_raw
    # - stripe_subscription_items_raw
    #
    # Then rerun this script. The tables will be recreated automatically.

    load_json_rows(
        client=client,
        table_name=SUBSCRIPTIONS_TABLE,
        rows=subscription_rows,
    )

    load_json_rows(
        client=client,
        table_name=SUBSCRIPTION_ITEMS_TABLE,
        rows=subscription_item_rows,
    )

    print("=" * 90)
    print("ETL finished successfully.")
    print("=" * 90)


if __name__ == "__main__":
    main()