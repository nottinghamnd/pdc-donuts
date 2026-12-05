# Paradise Donut Company: Serverless Menu

A web page that shows one store's donuts at a time (for example, `?store=provo`), built entirely from serverless AWS services:

| Layer | Service | What it does |
|---|---|---|
| Front end | **S3** (private bucket) + **CloudFront** | Serves `index.html`, CSS, JS and the donut images over HTTPS |
| API | **API Gateway** (HTTP API) | `GET /stores` and `GET /items?store=<id>`, with CORS enabled |
| Logic | **Lambda** (Python 3.12) | Queries DynamoDB and returns plain JSON |
| Data | **DynamoDB** (on-demand) | Stores and donuts, using a single-table design |
| IaC | **AWS SAM** (`template.yaml`) | Creates and updates all of the above |

## DynamoDB key design

| PK | SK | Holds |
|---|---|---|
| `STORES` | `STORE#provo` | Store name, location, tagline |
| `STORE#provo` | `ITEM#glazed` | One donut at that store: name, price, rating, calories, imageUrl |

The partition key is the store, so "what does store X carry?" is a single **Query** on `PK = STORE#<id>`, never a Scan. The sort key (`ITEM#<id>`) keeps each donut unique within its store. A donut sold at several stores, such as Original Glazed, is stored once per store, so each store can set its own price. The list of stores is also a Query, on `PK = STORES`.

## Project layout

```
template.yaml        SAM template: S3, CloudFront, API Gateway, Lambda, DynamoDB, IAM
src/app.py           Lambda function (Python)
site/                Web page: index.html, styles.css, app.js, images/
data/donuts.json     Stores and donuts (edit this to change the menu)
deploy.py            One-command deploy (SAM + upload + load data + clear cache)
```

## Deploy (Windows, PowerShell)

Prerequisites: AWS CLI v2, SAM CLI, Python 3.9+, `py -m pip install boto3`, and `aws configure` already run.

```powershell
cd path\to\pdc-donuts
py deploy.py
```

The first run takes about 5–10 minutes, most of it waiting for CloudFront. At the end it prints your live URLs. To change the menu or the page, edit `data/donuts.json` or `site/`, then run `py deploy.py` again.

Quick checks:
```powershell
aws cloudformation describe-stacks --stack-name pdc-donuts --query "Stacks[0].Outputs" --output table
curl.exe "<ApiUrl>/items?store=kyoto"
```

## Tear down (after grades are posted)

```powershell
$bucket = aws cloudformation describe-stacks --stack-name pdc-donuts --query "Stacks[0].Outputs[?OutputKey=='SiteBucketName'].OutputValue" --output text
aws s3 rm "s3://$bucket" --recursive
sam delete --stack-name pdc-donuts
```

## Note for AWS Academy Learner Lab accounts

Learner Lab doesn't allow creating IAM roles. If the deploy fails with an `iam:CreateRole` error, replace the `Policies:` block under `MenuFunction` with `Role: arn:aws:iam::<your-account-id>:role/LabRole` and run `py deploy.py` again.
