# Optional cloud path

No AWS resources are needed for the archive, training, browser demo or tests. The default app ignores S3 unless FIQ_USE_S3=1. The live football provider and its credentials are separate from AWS.

```mermaid
flowchart TD
  E["EventBridge schedule"] --> L["Lambda refresh"]
  A["football-data.org"] --> L
  L --> V{"Usable response?"}
  V -->|Yes| S["Private S3 snapshots"]
  V -->|No| C["CloudWatch errors"]
  L --> C
  S --> U["Streamlit"]
  T["Offline training"] --> M["Versioned model release"]
  M --> U
```

## Local check

Set FOOTBALL_DATA_TOKEN in the process environment and run `python -m aws.lambda_handler` at the project root. The local sink writes .local/latest/PL.json. The app can read the provider directly. The local file is for verification and is excluded from distribution. The test suite exercises the same writer interface and mocks the S3 call.

## Deployment checklist for an approved AWS account

Deployment may incur charges. Review the data plan, storage rights, request limits, IAM policies, region and budget before proceeding. No infrastructure creation runs in CI.

1. Use a private bucket with public access blocked, encryption and a lifecycle policy for older versions. A scheduled writer needs only the five latest object keys. Precreate /aws/lambda/footballiq-refresh and choose short log retention.
2. Create an execution role trusted by Lambda. Substitute your bucket, region and account in [write-policy.json](../aws/write-policy.json). The role writes snapshots and log events only. Use a separate read role for the app granting s3:GetObject on those five keys. Set the runtime region to match the bucket. Do not put long-lived AWS keys in Streamlit.
3. In a clean Linux Python 3.12 build environment, run the following at the project root. Keep the ZIP outside the staging directory.

```bash
mkdir -p build/package/src build/package/aws
python -m pip install -r aws/requirements.txt -t build/package
cp src/__init__.py src/config.py src/api.py build/package/src/
cp aws/lambda_handler.py build/package/aws/
(cd build/package && zip -qr ../refresh.zip .)
```

4. Create a Python 3.12 Lambda named footballiq-refresh with handler aws.lambda_handler.lambda_handler and the matching Linux architecture. Start with a 60 second timeout. Set S3_BUCKET, FIQ_SEASON and FOOTBALL_DATA_TOKEN via protected environment configuration. Restrict configuration access. Avoid tokens in events, logs, Git or the ZIP.
5. Test a single invocation with `{"league":"Premier League"}`. Confirm the latest object and collected_at_utc. Add separate schedules for the five European names from src/config.py only after verification. Stagger by several minutes and respect the provider plan. Restrict scheduler invocation permissions to that function. Monitor Lambda Errors, throttles and timestamp freshness. A failed validation preserves the previous object. Alert separately for missed schedules.
6. For the web process set FIQ_USE_S3=1, S3_BUCKET, AWS_REGION and FIQ_SEASON. MLS bypasses S3. Optionally archive data/history.csv, data/sources.json and artifacts/ under releases/<dataset-hash>/ using a separate release role. The dashboard consumes local model files. A release process must verify and stage them before restart. Never load untrusted pickle files.
7. To roll back, disable schedules, clear FIQ_USE_S3 and restore the preceding release. Remove unused schedules, roles, versions, log groups and compute after checking retention obligations.

The remote IAM policy, packaging, scheduler, billing and cloud execution have not been tested against an account. No DynamoDB or API Gateway is needed for these read-only snapshots.
