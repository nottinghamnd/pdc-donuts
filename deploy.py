#!/usr/bin/env python3
"""Deploy everything with one command:  python deploy.py

1. sam deploy          -> creates/updates the stack (S3, CloudFront, API Gateway, Lambda, DynamoDB)
2. writes site/config.js with the API URL
3. uploads the web page and images to S3
4. loads the store and donut data into DynamoDB
5. clears the CloudFront cache so the new files show up

Safe to run again whenever you change something.
"""
import json
import mimetypes
import pathlib
import shutil
import subprocess
import sys
import time
from decimal import Decimal

import boto3

STACK = "pdc-donuts"
ROOT = pathlib.Path(__file__).resolve().parent
SITE = ROOT / "site"


def step(msg):
    print(f"\n=== {msg} ===", flush=True)


def sam_deploy():
    sam = shutil.which("sam") or shutil.which("sam.cmd")
    if not sam:
        sys.exit("SAM CLI not found. Install it, open a new terminal, and run this again.")
    subprocess.run(
        [sam, "deploy",
         "--stack-name", STACK,
         "--capabilities", "CAPABILITY_IAM",
         "--resolve-s3",
         "--no-confirm-changeset",
         "--no-fail-on-empty-changeset"],
        cwd=ROOT, check=True,
    )


def stack_outputs(cfn):
    stack = cfn.describe_stacks(StackName=STACK)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}


def upload_site(s3, bucket):
    count = 0
    for path in sorted(SITE.rglob("*")):
        if path.is_file():
            key = path.relative_to(SITE).as_posix()
            ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            if path.suffix == ".svg":
                ctype = "image/svg+xml"
            cache = "no-cache" if path.suffix in (".html", ".js", ".css") else "public, max-age=86400"
            s3.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": ctype, "CacheControl": cache})
            count += 1
    print(f"Uploaded {count} files to s3://{bucket}")


def seed_table(table, site_url):
    data = json.loads((ROOT / "data" / "donuts.json").read_text(encoding="utf-8"), parse_float=Decimal)
    rows = 0
    with table.batch_writer(overwrite_by_pkeys=["PK", "SK"]) as batch:
        for s_order, store in enumerate(data["stores"]):
            batch.put_item(Item={
                "PK": "STORES", "SK": f"STORE#{store['id']}",
                "storeId": store["id"], "name": store["name"],
                "location": store["location"], "tagline": store["tagline"],
                "sortOrder": s_order,
            })
            rows += 1
            for i_order, item in enumerate(store["items"]):
                batch.put_item(Item={
                    "PK": f"STORE#{store['id']}", "SK": f"ITEM#{item['id']}",
                    "storeId": store["id"], "itemId": item["id"],
                    "name": item["name"], "description": item["description"],
                    "price": item["price"], "rating": item["rating"],
                    "calories": item["calories"],
                    "imageUrl": f"{site_url}/images/{item['image']}",
                    "sortOrder": i_order,
                })
                rows += 1
    print(f"Wrote {rows} rows to {table.name}")


def main():
    session = boto3.session.Session()
    if not session.region_name:
        sys.exit("No AWS region set. Run 'aws configure' first.")

    step("1/5 Deploying infrastructure with SAM (first run takes 5-10 minutes for CloudFront)")
    sam_deploy()

    out = stack_outputs(session.client("cloudformation"))
    site_url, api_url = out["SiteUrl"], out["ApiUrl"]

    step("2/5 Writing site/config.js")
    (SITE / "config.js").write_text(f'window.PDC_CONFIG = {{ apiUrl: "{api_url}" }};\n', encoding="utf-8")

    step("3/5 Uploading web page and images to S3")
    upload_site(session.client("s3"), out["SiteBucketName"])

    step("4/5 Loading stores and donuts into DynamoDB")
    seed_table(session.resource("dynamodb").Table(out["TableName"]), site_url)

    step("5/5 Clearing the CloudFront cache")
    session.client("cloudfront").create_invalidation(
        DistributionId=out["DistributionId"],
        InvalidationBatch={"Paths": {"Quantity": 1, "Items": ["/*"]}, "CallerReference": str(time.time())},
    )

    print(f"""
Done!
  Site:  {site_url}/?store=provo
         {site_url}/?store=kyoto
         {site_url}/?store=paris
  API:   {api_url}/items?store=provo
(If the site shows an error at first, wait a minute for CloudFront to finish, then refresh.)
""")


if __name__ == "__main__":
    main()
