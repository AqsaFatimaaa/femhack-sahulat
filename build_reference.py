"""Run once on your laptop:  python build_reference.py "<path to Sahulat_Data_Pack/clean>"
Creates reference.json (providers, services, customer ids) that is zipped with the Lambda."""
import csv
import json
import pathlib
import sys

clean = pathlib.Path(sys.argv[1])

services = {}
with open(clean / "services.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        services[r["service_id"]] = {
            "name": r["service_name"],
            "category": r["category"],
            "min": int(r["min_price_pkr"]),
            "max": int(r["max_price_pkr"]),
        }

providers = []
with open(clean / "providers.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        providers.append({
            "provider_id": r["provider_id"],
            "service_id": r["service_id"],
            "areas": [a.strip() for a in r["areas_served"].split(";") if a.strip()],
        })

with open(clean / "customers.csv", encoding="utf-8-sig") as f:
    customers = [r["customer_id"] for r in csv.DictReader(f)]

with open("reference.json", "w", encoding="utf-8") as f:
    json.dump({"services": services, "providers": providers, "customers": customers}, f)

print(f"services={len(services)} providers={len(providers)} customers={len(customers)}")
