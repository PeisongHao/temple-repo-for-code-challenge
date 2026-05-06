import os
import time
import uuid
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Tuple

import stripe
from dotenv import load_dotenv
from dateutil.relativedelta import relativedelta


# ============================================================
# Environment
# ============================================================

load_dotenv()

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

if not stripe.api_key:
    raise RuntimeError("Missing STRIPE_SECRET_KEY in .env")


# ============================================================
# Config
# ============================================================

RUN_ID = uuid.uuid4().hex[:8]

START_DATE = datetime(2025, 11, 1, 0, 0, 0, tzinfo=timezone.utc)

MONTHS_TO_SIMULATE = 6

MIN_CUSTOMERS_PER_MONTH = 50
MAX_CUSTOMERS_PER_MONTH = 100

@dataclass
class CreatedRecord:
    month_number: int
    target_status: str
    customer_id: str
    subscription_id: str
    price_id: str

def to_timestamp(dt: datetime) -> int:
    return int(dt.timestamp())


def simulated_month_start(month_number: int) -> datetime:
    """
    month_number starts from 1.
    Month 1 = START_DATE.
    Month 2 = START_DATE + 1 month.
    """
    return START_DATE + relativedelta(months=month_number - 1)


def get_price_ids_from_env() -> List[str]:
    """
    Read manually created Stripe recurring Price IDs from .env.
    Example:
    STRIPE_PRICE_IDS=price_xxx1,price_xxx2,price_xxx3
    """
    raw_price_ids = os.getenv("STRIPE_PRICE_IDS")

    if not raw_price_ids:
        raise RuntimeError(
            "Missing STRIPE_PRICE_IDS in .env. "
            "Example: STRIPE_PRICE_IDS=price_xxx1,price_xxx2,price_xxx3"
        )

    price_ids = [
        price_id.strip()
        for price_id in raw_price_ids.split(",")
        if price_id.strip()
    ]

    if len(price_ids) < 1:
        raise RuntimeError("STRIPE_PRICE_IDS is empty.")

    for price_id in price_ids:
        if not price_id.startswith("price_"):
            raise RuntimeError(
                f"Invalid Stripe Price ID: {price_id}. "
                "It should start with 'price_', not 'prod_'."
            )

    return price_ids


def wait_for_test_clock_ready(clock_id: str, timeout_seconds: int = 300):
    start = time.time()

    while True:
        clock = stripe.test_helpers.TestClock.retrieve(clock_id)

        if clock.status == "ready":
            return clock

        elapsed = time.time() - start

        if elapsed > timeout_seconds:
            raise TimeoutError(
                f"Test clock {clock_id} did not become ready within "
                f"{timeout_seconds} seconds."
            )

        print(f"Clock status={clock.status}. Waiting 5 seconds...")
        time.sleep(5)


def create_test_clock_for_batch(month_number: int, batch_number: int):
    month_start = simulated_month_start(month_number)

    clock = stripe.test_helpers.TestClock.create(
        frozen_time=to_timestamp(month_start),
        name=f"mrr-dashboard-run-{RUN_ID}-m{month_number}-b{batch_number}",
    )

    print(
        f"Created Test Clock: {clock.id} "
        f"for month={month_number}, batch={batch_number}"
    )

    return clock


def advance_clock_to(clock_id: str, target_dt: datetime):
    clock = stripe.test_helpers.TestClock.retrieve(clock_id)

    if to_timestamp(target_dt) <= clock.frozen_time:
        return

    print(f"Advancing Test Clock to {target_dt.isoformat()}")

    stripe.test_helpers.TestClock.advance(
        clock_id,
        frozen_time=to_timestamp(target_dt),
    )

    wait_for_test_clock_ready(clock_id)

def create_test_clock_for_batch(month_number: int, batch_number: int):
    month_start = simulated_month_start(month_number)

    clock = stripe.test_helpers.TestClock.create(
        frozen_time=to_timestamp(month_start),
        name=f"mrr-dashboard-run-{RUN_ID}-m{month_number}-b{batch_number}",
    )

    print(
        f"Created Test Clock: {clock.id} "
        f"for month={month_number}, batch={batch_number}"
    )

    return clock


def chunk_list(items, chunk_size):
    for i in range(0, len(items), chunk_size):
        yield items[i:i + chunk_size]

def random_month_status_counts(total_customers: int) -> Tuple[int, int, int]:
    """
    Randomly split monthly customers into:
    active / past_due / canceled

    Goal:
    - active is usually the majority
    - past_due and canceled both appear
    - each month total customers stay between 50 and 100
    """

    # active rate randomly between 70% and 88%
    active_rate = random.uniform(0.70, 0.88)

    # past_due rate randomly between 5% and 15%
    past_due_rate = random.uniform(0.05, 0.15)

    active_count = int(total_customers * active_rate)
    past_due_count = int(total_customers * past_due_rate)
    canceled_count = total_customers - active_count - past_due_count

    # Make sure each month has at least 2 past_due and 2 canceled
    if past_due_count < 2:
        past_due_count = 2

    if canceled_count < 2:
        canceled_count = 2

    active_count = total_customers - past_due_count - canceled_count

    # Safety fallback
    if active_count < 1:
        active_count = 1
        remaining = total_customers - active_count
        past_due_count = max(1, remaining // 2)
        canceled_count = remaining - past_due_count

    return active_count, past_due_count, canceled_count


# ============================================================
# Stripe Customer / Payment / Subscription helpers
# ============================================================

def create_customer(
    month_number: int,
    customer_index: int,
    target_status: str,
    clock_id: str,
):
    """
    Create Stripe customer attached to the shared Test Clock.
    """
    customer = stripe.Customer.create(
        email=f"{target_status}_m{month_number}_{customer_index}_{RUN_ID}@example.com",
        name=f"{target_status.title()} Customer M{month_number}-{customer_index}",
        test_clock=clock_id,
        metadata={
            "challenge": "ai_native_mrr_dashboard",
            "run_id": RUN_ID,
            "simulated_month": str(month_number),
            "target_status": target_status,
        },
    )

    return customer


def attach_success_payment_method(customer_id: str):
    """
    Attach a successful Stripe test card to customer using a test token.

    This avoids sending raw card numbers directly to the Stripe API.
    """
    customer = stripe.Customer.modify(
        customer_id,
        source="tok_visa",
    )

    return customer


def create_active_subscription(
    customer_id: str,
    price_id: str,
    month_number: int,
):
    """
    Create active subscription using automatic card payment.
    """
    attach_success_payment_method(customer_id)

    subscription = stripe.Subscription.create(
        customer=customer_id,
        items=[
            {
                "price": price_id,
                "quantity": random.choice([1, 1, 1, 2]),
            }
        ],
        collection_method="charge_automatically",
        payment_behavior="allow_incomplete",
        metadata={
            "challenge": "ai_native_mrr_dashboard",
            "run_id": RUN_ID,
            "simulated_month": str(month_number),
            "target_status": "active",
        },
        expand=["latest_invoice.payment_intent"],
    )

    return subscription


def create_past_due_target_subscription(
    customer_id: str,
    price_id: str,
    month_number: int,
):
    """
    Create invoice-based subscription.

    We do NOT pay the invoice.
    After due date passes, it should become past_due depending on Stripe Billing settings.
    """
    subscription = stripe.Subscription.create(
        customer=customer_id,
        items=[
            {
                "price": price_id,
                "quantity": random.choice([1, 1, 1, 2]),
            }
        ],
        collection_method="send_invoice",
        days_until_due=1,
        metadata={
            "challenge": "ai_native_mrr_dashboard",
            "run_id": RUN_ID,
            "simulated_month": str(month_number),
            "target_status": "past_due",
        },
    )

    return subscription


def create_canceled_target_subscription(
    customer_id: str,
    price_id: str,
    month_number: int,
):
    """
    Create active subscription first.
    It will be canceled later in the same simulated month.
    """
    subscription = create_active_subscription(
        customer_id=customer_id,
        price_id=price_id,
        month_number=month_number,
    )

    stripe.Subscription.modify(
        subscription.id,
        metadata={
            "challenge": "ai_native_mrr_dashboard",
            "run_id": RUN_ID,
            "simulated_month": str(month_number),
            "target_status": "canceled",
        },
    )

    return subscription


def create_customer_with_subscription(
    month_number: int,
    customer_index: int,
    target_status: str,
    clock_id: str,
    price_ids: List[str],
) -> CreatedRecord:
    """
    Create customer and corresponding subscription based on target_status.
    """
    price_id = random.choice(price_ids)

    customer = create_customer(
        month_number=month_number,
        customer_index=customer_index,
        target_status=target_status,
        clock_id=clock_id,
    )

    if target_status == "active":
        subscription = create_active_subscription(
            customer_id=customer.id,
            price_id=price_id,
            month_number=month_number,
        )

    elif target_status == "past_due":
        subscription = create_past_due_target_subscription(
            customer_id=customer.id,
            price_id=price_id,
            month_number=month_number,
        )

    elif target_status == "canceled":
        subscription = create_canceled_target_subscription(
            customer_id=customer.id,
            price_id=price_id,
            month_number=month_number,
        )

    else:
        raise ValueError(f"Unknown target_status: {target_status}")

    print(
        f"Created {target_status} target | "
        f"month={month_number}, "
        f"customer={customer.id}, "
        f"subscription={subscription.id}, "
        f"price={price_id}"
    )

    return CreatedRecord(
        month_number=month_number,
        target_status=target_status,
        customer_id=customer.id,
        subscription_id=subscription.id,
        price_id=price_id,
    )


def cancel_subscription(record: CreatedRecord):
    """
    Cancel a subscription.
    """
    try:
        stripe.Subscription.cancel(record.subscription_id)

        print(
            f"Canceled subscription | "
            f"month={record.month_number}, "
            f"subscription={record.subscription_id}"
        )

    except Exception as e:
        print(f"Failed to cancel subscription={record.subscription_id}: {e}")


def retrieve_status_counts(records: List[CreatedRecord]) -> Dict[str, int]:
    """
    Retrieve current Stripe status counts for given subscriptions.
    """
    counts: Dict[str, int] = {}

    for record in records:
        try:
            subscription = stripe.Subscription.retrieve(record.subscription_id)
            status = subscription.status
            counts[status] = counts.get(status, 0) + 1

        except Exception as e:
            print(f"Failed to retrieve subscription={record.subscription_id}: {e}")

    return counts


# ============================================================
# Main
# ============================================================

def print_header(price_ids: List[str]):
    print("=" * 90)
    print("Stripe Test Data Generator for AI-Native MRR Dashboard")
    print("=" * 90)
    print(f"RUN_ID: {RUN_ID}")
    print(f"START_DATE: {START_DATE.isoformat()}")
    print(f"MONTHS_TO_SIMULATE: {MONTHS_TO_SIMULATE}")
    print(f"Customers per month: {MIN_CUSTOMERS_PER_MONTH}-{MAX_CUSTOMERS_PER_MONTH}")
    print(f"Using existing Stripe Price IDs: {price_ids}")
    print("=" * 90)


def main():
    price_ids = get_price_ids_from_env()
    print_header(price_ids)

    all_records: List[CreatedRecord] = []
    global_customer_index = 0

    for month_number in range(1, MONTHS_TO_SIMULATE + 1):
        print("\n" + "=" * 90)
        print(f"Simulated Month {month_number}")
        print("=" * 90)

        total_customers = random.randint(
            MIN_CUSTOMERS_PER_MONTH,
            MAX_CUSTOMERS_PER_MONTH,
        )

        active_count, past_due_count, canceled_count = random_month_status_counts(
            total_customers
        )

        print(
            f"Month {month_number} plan: "
            f"total={total_customers}, "
            f"active={active_count}, "
            f"past_due={past_due_count}, "
            f"canceled={canceled_count}"
        )

        target_statuses = (
            ["active"] * active_count
            + ["past_due"] * past_due_count
            + ["canceled"] * canceled_count
        )

        random.shuffle(target_statuses)

        month_records: List[CreatedRecord] = []

        for batch_number, status_batch in enumerate(chunk_list(target_statuses, 3), start=1):
            clock = create_test_clock_for_batch(
                month_number=month_number,
                batch_number=batch_number,
            )

            batch_records: List[CreatedRecord] = []
            canceled_target_records: List[CreatedRecord] = []

            for target_status in status_batch:
                global_customer_index += 1

                record = create_customer_with_subscription(
                    month_number=month_number,
                    customer_index=global_customer_index,
                    target_status=target_status,
                    clock_id=clock.id,
                    price_ids=price_ids,
                )

                batch_records.append(record)
                month_records.append(record)
                all_records.append(record)

                if target_status == "canceled":
                    canceled_target_records.append(record)

            month_start = simulated_month_start(month_number)
            day_3 = month_start + relativedelta(days=3)
            day_5 = month_start + relativedelta(days=5)

            advance_clock_to(clock.id, day_3)

            for record in canceled_target_records:
                cancel_subscription(record)

            advance_clock_to(clock.id, day_5)

        month_status_counts = retrieve_status_counts(month_records)

        print("-" * 90)
        print(f"Month {month_number} final status counts for this monthly cohort:")
        print(month_status_counts)

    final_counts = retrieve_status_counts(all_records)

    print("\n" + "=" * 90)
    print("FINAL SUMMARY")
    print("=" * 90)
    print(f"RUN_ID: {RUN_ID}")
    print(f"Total customers created: {global_customer_index}")
    print(f"Total subscriptions created: {len(all_records)}")
    print(f"Final subscription status counts across all cohorts: {final_counts}")

    print("\nUse this RUN_ID later for ETL filtering:")
    print(RUN_ID)

    print("\nCreated records:")
    for record in all_records:
        print(
            {
                "month_number": record.month_number,
                "target_status": record.target_status,
                "customer_id": record.customer_id,
                "subscription_id": record.subscription_id,
                "price_id": record.price_id,
            }
        )


if __name__ == "__main__":
    main()