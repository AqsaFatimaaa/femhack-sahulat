"""lambda_bookings_ingest
Triggered by EventBridge every minute. Writes 20-50 synthetic booking events to
s3://<BUCKET>/raw/bookings/YYYY/MM/DD/HHMM.json  (time = Pakistan time, UTC+5).
The contract (timestamp, source, record count, status) is stored both as S3
object metadata and inside the file.
About 10% of events are status updates of bookings from the previous minute's
file, so the Snowflake MERGE on booking_id has real work to do.
"""
import json
import os
import random
from datetime import datetime, timedelta, timezone

import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET"]
PKT = timezone(timedelta(hours=5))

# Loaded once per cold start, not on every invocation.
with open(os.path.join(os.path.dirname(__file__), "reference.json"), encoding="utf-8") as f:
    REF = json.load(f)

CHANNELS = ["App", "Web", "AI Assistant"]
METHODS = ["Card", "JazzCash", "Easypaisa", "Cash on Service", "Sahulat Wallet", "Raast"]
NEW_STATUS = ["Pending"] * 6 + ["In Progress"] * 2 + ["Completed", "Cancelled"]
NEXT_STATUS = {
    "Pending": ["In Progress", "Completed", "Cancelled", "No-show"],
    "In Progress": ["Completed", "Cancelled"],
}


def key_for(dt):
    return f"raw/bookings/{dt:%Y/%m/%d/%H%M}.json"


def new_booking(now, seq):
    provider = random.choice(REF["providers"])
    service = REF["services"][provider["service_id"]]
    price = round(random.randint(service["min"], service["max"]), -1)
    stamp = f"{now:%Y-%m-%d %H:%M:%S}"
    return {
        "booking_id": f"BL{now:%y%m%d%H%M}{seq:02d}",
        "customer_id": random.choice(REF["customers"]),
        "provider_id": provider["provider_id"],
        "service_id": provider["service_id"],
        "area": random.choice(provider["areas"]),
        "booked_at": stamp,
        "scheduled_for": f"{(now + timedelta(days=random.randint(0, 5))):%Y-%m-%d}",
        "status": random.choice(NEW_STATUS),
        "quoted_price_pkr": price,
        "channel": random.choice(CHANNELS),
        "payment_method": random.choice(METHODS),
        "amount_pkr": price,
        "updated_at": stamp,
    }


def previous_minute_records(now):
    try:
        obj = s3.get_object(Bucket=BUCKET, Key=key_for(now - timedelta(minutes=1)))
        return json.loads(obj["Body"].read())["records"]
    except ClientError:
        return []  # first run or file missing: just no updates this minute


def lambda_handler(event, context):
    now = datetime.now(PKT).replace(second=0, microsecond=0)
    total = random.randint(20, 50)

    # status updates (same booking_id, newer updated_at)
    candidates = [r for r in previous_minute_records(now) if r["status"] in NEXT_STATUS]
    random.shuffle(candidates)
    updates = []
    for r in candidates[: max(1, total // 10)]:
        r = dict(r)
        r["status"] = random.choice(NEXT_STATUS[r["status"]])
        r["updated_at"] = f"{now:%Y-%m-%d %H:%M:%S}"
        updates.append(r)

    records = updates + [new_booking(now, i) for i in range(total - len(updates))]

    contract = {
        "timestamp": now.isoformat(),
        "source": "bookings",
        "record_count": len(records),
        "status": "ok",
    }
    body = json.dumps({"contract": contract, "records": records})
    key = key_for(now)

    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=body.encode("utf-8"),
        ContentType="application/json",
        Metadata={  # S3 metadata values must be strings
            "timestamp": contract["timestamp"],
            "source": contract["source"],
            "record-count": str(contract["record_count"]),
            "status": contract["status"],
        },
    )
    print(f"wrote s3://{BUCKET}/{key} records={len(records)} updates={len(updates)}")
    return {"key": key, "record_count": len(records)}
