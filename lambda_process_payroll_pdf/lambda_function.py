import json
import boto3
import PyPDF2
from io import BytesIO

s3_client = boto3.client('s3')

def lambda_handler(event, context):
    """Process PDF from S3 bucket"""
    try:
        # Get bucket and key from event
        bucket = event['Records'][0]['s3']['bucket']['name']
        key = event['Records'][0]['s3']['object']['key']
        
        # Download PDF from S3
        response = s3_client.get_object(Bucket=bucket, Key=key)
        pdf_content = response['Body'].read()
        
        # Extract text from PDF
        pdf_reader = PyPDF2.PdfReader(BytesIO(pdf_content))
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text()
        
        # Process the extracted text (add your payroll logic here)
        result = process_payroll_data(text)
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'PDF processed successfully',
                'bucket': bucket,
                'key': key,
                'text_length': len(text),
                'result': result
            })
        }
        
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e)
            })
        }

def process_payroll_data(text):
    """Process extracted payroll text - implement your logic here"""
    # Basic example - count lines and words
    lines = text.split('\n')
    words = text.split()
    
    return {
        'lines_count': len(lines),
        'words_count': len(words),
        'preview': text[:200] + '...' if len(text) > 200 else text
    }