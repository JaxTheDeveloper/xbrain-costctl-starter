"""tag — add or update tags on one resource.

WHAT YOU MUST BUILD
-------------------
4 dispatch functions, one per resource type. Each accepts a resource id
and a list of `{"Key": ..., "Value": ...}` dicts, and applies the tags.

Tagging semantics across AWS services is INCONSISTENT — make sure you read
the boto3 doc page for each API before implementing.

HELPERS YOU CAN USE
-------------------
From commands._common:
  parse_kv(s) -> (k, v)

AWS APIS YOU'LL NEED
--------------------
- EC2:    ec2.create_tags(Resources=[id], Tags=[{Key,Value}, ...])
            (works for both instances and volumes — same API)
- RDS:    rds.add_tags_to_resource(ResourceName=<ARN>, Tags=[...])
            Note: you need the ARN, not the DB id. Fetch via:
              rds.describe_db_instances(DBInstanceIdentifier=id)["DBInstances"][0]["DBInstanceArn"]
- S3:     s3.put_bucket_tagging(Bucket=name, Tagging={"TagSet": [...]})
            CAUTION: put_bucket_tagging REPLACES the entire tag set.
            You MUST first get_bucket_tagging, merge with new tags, then put.
            If get_bucket_tagging raises ClientError (no existing tags),
            treat that as empty list and just put the new tags.

EXPECTED OUTPUT
---------------
    Applied 2 tag(s) to ec2 i-0abc: Owner=alice, Application=HealthBot

VERIFY MANUALLY (no test file for this command)
-----------------------------------------------
    ./costctl.py tag ec2 --id <real-id> --set Owner=alice
    ./costctl.py list ec2 --tag Owner=alice
    # should appear in the list.

USEFUL COMBO
------------
    ./costctl.py tag ec2 \\
      --id $(./costctl.py list ec2 --missing-tag Application | awk 'NR==4{print $1}') \\
      --set Application=HealthBot
"""
from commands._common import aws_client, parse_kv


def _to_tags(set_args):
    """Convert ['k1=v1', 'k2=v2'] to [{'Key':'k1','Value':'v1'}, ...]."""
    tags = []
    for s in set_args or []:
        k, v = parse_kv(s)
        tags.append({"Key": k, "Value": v})
    return tags


def _tag_ec2(rid, tags):
    ec2 = aws_client("ec2")
    ec2.create_tags(Resources=[rid], Tags=tags)
    return tags


def _tag_rds(rid, tags):
    rds = aws_client("rds")
    resp = rds.describe_db_instances(DBInstanceIdentifier=rid)
    arn = resp.get("DBInstances", [])[0].get("DBInstanceArn")
    rds.add_tags_to_resource(ResourceName=arn, Tags=tags)
    return tags


def _tag_s3(rid, tags):
    s3 = aws_client("s3")
    # fetch existing tags, treat missing tagging as empty
    existing = {}
    try:
        resp = s3.get_bucket_tagging(Bucket=rid)
        existing = {t["Key"]: t["Value"] for t in resp.get("TagSet", [])}
    except Exception:
        existing = {}
    # merge
    for t in tags:
        existing[t["Key"]] = t["Value"]
    new_tagset = [{"Key": k, "Value": v} for k, v in existing.items()]
    s3.put_bucket_tagging(Bucket=rid, Tagging={"TagSet": new_tagset})
    return new_tagset


def _tag_volume(rid, tags):
    ec2 = aws_client("ec2")
    ec2.create_tags(Resources=[rid], Tags=tags)
    return tags


DISPATCH = {
    "ec2": _tag_ec2,
    "rds": _tag_rds,
    "s3": _tag_s3,
    "volume": _tag_volume,
}


def run(args):
    """Entry point.

    Args set by argparse:
        args.type  — one of "ec2", "rds", "s3", "volume"
        args.id    — resource identifier
        args.set   — list[str], each "key=value"
    """
    fn = DISPATCH.get(args.type)
    if not fn:
        print(f"Unknown type: {args.type}")
        return
    tags = _to_tags(args.set)
    try:
        applied = fn(args.id, tags)
        # build summary string
        kvs = []
        for t in (applied or tags):
            kvs.append(f"{t['Key']}={t['Value']}")
        print(f"Applied {len(kvs)} tag(s) to {args.type} {args.id}: {', '.join(kvs)}")
    except Exception as e:
        # best-effort friendly message
        print(f"Error applying tags: {e}")
