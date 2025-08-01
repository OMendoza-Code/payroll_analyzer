# Lambda Process Payroll PDF

AWS Lambda function to process payroll PDF files from S3.

## Setup

1. Install dependencies and create deployment package:
```bash
chmod +x deploy.sh
./deploy.sh
```

2. Upload `lambda_function.zip` to AWS Lambda

3. Configure S3 trigger for your bucket

## Function Details

- **Trigger**: S3 bucket events (PUT/POST)
- **Runtime**: Python 3.9+
- **Handler**: `lambda_function.lambda_handler`
- **Dependencies**: boto3, PyPDF2

## Environment Variables

Set these in Lambda configuration:
- `AWS_REGION`: Your AWS region

## IAM Permissions

Lambda execution role needs:
- `s3:GetObject` on source bucket
- `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`