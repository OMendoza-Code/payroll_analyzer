import json
import boto3

s3_client = boto3.client('s3')
bedrock_client = boto3.client('bedrock-runtime')

def lambda_handler(event, context):
    """Process PDF from S3 bucket"""
    try:
        # Get bucket and key from event
        bucket = event['Records'][0]['s3']['bucket']['name']
        key = event['Records'][0]['s3']['object']['key']
        
        # Download PDF from S3
        response = s3_client.get_object(Bucket=bucket, Key=key)
        pdf_content = response['Body'].read()
        
        # Process PDF with Nova Lite
        result = process_pdf_with_nova(pdf_content, key)
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'PDF processed successfully',
                'bucket': bucket,
                'key': key,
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

def process_pdf_with_nova(pdf_content, filename):
    """Process PDF with Nova Lite using converse API"""
    try:
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "document": {
                            "format": "pdf",
                            "name": filename,
                            "source": {
                                "bytes": pdf_content
                            }
                        }
                    },
                    {
                        "text": "El documento contiene recibos de nómina, uno por página. Lee página por página y devuelve en formato JSON una lista con el nombre del trabajador y el total devengado de cada página: [{\"page\": 1, \"worker_name\": \"nombre\", \"total_earnings\": \"monto\"}]"
                    }
                ]
            }
        ]
        
        inf_params = {"maxTokens": 1000, "topP": 0.1, "temperature": 0.3}
        
        response = bedrock_client.converse(
            modelId='us.amazon.nova-lite-v1:0',
            messages=messages,
            inferenceConfig=inf_params
        )
        
        response_text = response['output']['message']['content'][0]['text']
        
        # Try to extract JSON from response
        try:
            payroll_data = json.loads(response_text)
        except:
            # If not valid JSON, return raw response
            payroll_data = {"raw_response": response_text}
        
        return {
            'status': 'success',
            'payroll_records': payroll_data
        }
        
    except Exception as e:
        return {
            'status': 'error',
            'error': str(e)
        }