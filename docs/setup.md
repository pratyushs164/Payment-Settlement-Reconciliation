# Setup

## 1. Set an AWS budget alert

1. Open **Billing and Cost Management → Budgets** in the AWS console.
2. Choose **Create budget**, then create a monthly cost budget. Set a small
   amount appropriate for your account and choose **Fixed** for the period.
3. Add an alert threshold (for example, 50% actual spend and 80% forecasted
   spend) and enter an email address for notifications.
4. Create the budget and follow the email verification link. Check the budget
   page to confirm its status.

AWS documents the current console flow in [Creating a budget](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-create.html).

## 2. Create a private S3 bucket

1. In **Amazon S3 → Buckets**, choose **Create bucket** and use a globally
   unique name in the AWS Region you intend to use.
2. Keep **Block all public access** enabled, leave ACLs disabled with
   **Bucket owner enforced**, and enable default encryption (SSE-S3 is fine
   for this exercise).
3. Create the bucket. Do not add a public bucket policy or public access point.
4. Record the bucket name and Region for the smoke test and Databricks storage
   credential setup.

## 3. Create a bucket-scoped IAM policy

In **IAM → Policies → Create policy → JSON**, create a customer managed policy.
Replace `YOUR_BUCKET_NAME` with the bucket name from step 2. This grants list
access only on that bucket and object read/write access only to its objects;
it does not grant access to other buckets or bucket administration.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListThisBucket",
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME"
    },
    {
      "Sid": "ReadWriteObjectsInThisBucket",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/*"
    }
  ]
}
```

Name and create the policy, then attach it to the specific IAM role or user
that runs the smoke test. Prefer a role and temporary credentials where
available. The Databricks external location requires a Databricks storage
credential whose AWS role can assume a role trusted by the bucket account;
the policy above alone does not create that trust relationship. Add any
permissions needed for your chosen Databricks access pattern to that role,
keeping resources scoped to this bucket. Review [IAM policy guidance](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies.html).

## 4. Try a Databricks external location

1. In the Databricks workspace, open **Catalog → External Data → Credentials**
   and create an AWS IAM role credential. Use a dedicated role with a trust
   policy for the Databricks generated external ID and principal shown by the
   credential wizard. Apply the bucket-scoped access policy from step 3 to
   that role.
2. Open **External Locations → Create location**. Enter a name and the URL
   `s3://YOUR_BUCKET_NAME/`, then select the AWS credential you created.
3. Validate and create the location. Grant only the needed privileges to the
   intended users or groups. If validation fails, verify the role trust,
   external ID, bucket Region, and bucket-scoped permissions.

See Databricks' current [AWS storage credential and external location setup](https://docs.databricks.com/aws/en/connect/unity-catalog/cloud-storage/s3) for the UI and role trust requirements.

## Smoke test

Install dependencies and configure AWS credentials using the normal AWS
credential chain, plus the Databricks environment variables. The test uploads
a small text object to S3, downloads that same object, and uploads its bytes to
the Unity Catalog volume `/Volumes/workspace/recon/landing`.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export AWS_REGION=us-east-1
export S3_BUCKET=your-private-bucket
export DATABRICKS_HOST=https://your-workspace-url
export DATABRICKS_TOKEN=your-personal-access-token
python infra/smoke_test.py
```

`DATABRICKS_TOKEN` is optional when the Databricks SDK can authenticate through
another supported method. The AWS SDK uses the standard boto3 credential
chain; do not commit credentials or `.env` files.
