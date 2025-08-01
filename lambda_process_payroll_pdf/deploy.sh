#!/bin/bash

# Install dependencies
pip install -r requirements.txt -t .

# Create deployment package
zip -r lambda_function.zip . -x "*.sh" "*.md"

echo "Deployment package created: lambda_function.zip"
echo "Upload this to AWS Lambda or use AWS CLI/SAM for deployment"