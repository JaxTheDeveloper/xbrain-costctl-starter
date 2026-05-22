"""cost — show cost of resources matching a tag, over the last N days.

WHAT YOU MUST BUILD
-------------------
A function that:
  1. Queries Cost Explorer (`ce.get_cost_and_usage`) for the last N days
  2. Filters by a tag (e.g. Application=HealthBot)
  3. Groups by SERVICE dimension
  4. Sums per-service costs across the date range
  5. Prints services sorted descending by cost, plus a TOTAL row

HELPERS YOU CAN USE
-------------------
From commands._common:
  parse_kv(s) -> (k, v)             # "Application=HealthBot" -> tuple

AWS APIS YOU'LL NEED
--------------------
ce = boto3.client("ce")
ce.get_cost_and_usage(
    TimePeriod={"Start": "YYYY-MM-DD", "End": "YYYY-MM-DD"},
    Granularity="DAILY",
    Metrics=["UnblendedCost"],
    Filter={"Tags": {"Key": "<tag_key>", "Values": ["<tag_value>"]}},
    GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
)

The response has `ResultsByTime` (one entry per day), each with `Groups` —
each group has `Keys=[service_name]` and `Metrics={"UnblendedCost":{"Amount":"1.23"}}`.

EXPECTED OUTPUT FORMAT
----------------------
    Cost for Application=HealthBot over last 7 days (2026-05-14 → 2026-05-21):
    ------------------------------------------------------------
      Amazon Elastic Compute Cloud - Compute        $    8.42
      Amazon Relational Database Service             $    5.18
      ...
    ------------------------------------------------------------
      TOTAL                                          $   13.80

GOTCHAS
-------
- Cost data lags 8–24h. If --days 1 returns nothing, try --days 7.
- Tag filter requires that you have ACTIVATED cost allocation tags in Billing.
- Amount field is a STRING in the response — cast to float before summing.

VERIFY MANUALLY (no test file for this command)
-----------------------------------------------
    ./costctl.py cost --tag Application=<your-app> --days 7

The first time you run this, double-check against the AWS Console
(Cost Management → Cost Explorer → filter by same tag + same range).
Output should match within a few cents.
"""
import boto3
from collections import defaultdict
from datetime import date, timedelta

from commands._common import parse_kv


def run(args):
    """Entry point.

    Args set by argparse:
        args.tag   — "key=value" string (REQUIRED)
        args.days  — int, default 7
    """
    # parse tag
    tag_key, tag_val = parse_kv(args.tag)
    days = int(args.days or 7)
    end = date.today()
    start = end - timedelta(days=days)

    ce = boto3.client("ce")
    resp = ce.get_cost_and_usage(
      TimePeriod={"Start": start.isoformat(), "End": end.isoformat()},
      Granularity="DAILY",
      Metrics=["UnblendedCost"],
      Filter={"Tags": {"Key": tag_key, "Values": [tag_val]}},
      GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
    )

    totals = defaultdict(float)
    for day in resp.get("ResultsByTime", []):
      for g in day.get("Groups", []):
        service = g.get("Keys", ["Unknown"])[0]
        amount = float(g.get("Metrics", {}).get("UnblendedCost", {}).get("Amount", "0"))
        totals[service] += amount

    # print report
    print(f"Cost for {tag_key}={tag_val} over last {days} days ({start.isoformat()} -> {end.isoformat()}):")
    print("-" * 60)
    total_all = 0.0
    if totals:
      for service, amt in sorted(totals.items(), key=lambda kv: kv[1], reverse=True):
        print(f"  {service:40} $ {amt:8.2f}")
        total_all += amt
    else:
      print("  No line-item groups returned for this tag.")
      print("\nDebug: AWS Cost Explorer response summary:")
      results = resp.get('ResultsByTime', [])
      print(f"  ResultsByTime entries: {len(results)}")
      for day in results:
        print(f"    {day.get('TimePeriod', {}).get('Start')} -> {day.get('TimePeriod', {}).get('End')}: {len(day.get('Groups', []))} groups")
      if results:
        print("\n  First day raw groups:")
        first_day = results[0]
        for g in first_day.get('Groups', []):
          print(f"    service={g.get('Keys', ['Unknown'])[0]}, amount={g.get('Metrics', {}).get('UnblendedCost', {}).get('Amount')}")
      if not args.debug:
        print("\nUse --debug for more raw output, or verify that the tag is activated as a cost allocation tag in Billing.")
    print("-" * 60)
    print(f"  TOTAL{('' if totals else ''):39} $ {total_all:8.2f}")
