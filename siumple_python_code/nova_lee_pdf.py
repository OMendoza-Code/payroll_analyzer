import json
import boto3
import csv
from PyPDF2 import PdfReader, PdfWriter
from io import BytesIO
from datetime import datetime

client = boto3.client(
    "bedrock-runtime",
    region_name="eu-west-1",
)
MODEL_ID = "eu.amazon.nova-lite-v1:0"

def split_pdf_chunks(pdf_bytes, chunk_size=10):
    reader = PdfReader(BytesIO(pdf_bytes))
    total_pages = len(reader.pages)
    print(f"Total pages in PDF: {total_pages}")
    chunks = []
    
    for i in range(0, total_pages, chunk_size):
        writer = PdfWriter()
        end = min(i + chunk_size, total_pages)
        
        print(f"Creating chunk {len(chunks)+1}: pages {i+1} to {end}")
        
        for j in range(i, end):
            writer.add_page(reader.pages[j])
        
        chunk_io = BytesIO()
        writer.write(chunk_io)
        chunk_bytes = chunk_io.getvalue()
        
        # Debug: check chunk size
        chunk_reader = PdfReader(BytesIO(chunk_bytes))
        actual_pages = len(chunk_reader.pages)
        print(f"Chunk {len(chunks)+1} created with {actual_pages} pages, size: {len(chunk_bytes)} bytes")
        
        chunks.append({
            'bytes': chunk_bytes,
            'start': i + 1,
            'end': end,
            'actual_pages': actual_pages
        })
    
    print(f"Created {len(chunks)} chunks total")
    return chunks

def process_chunk(chunk_bytes, start_page):
    # Debug: verify chunk content
    chunk_reader = PdfReader(BytesIO(chunk_bytes))
    chunk_pages = len(chunk_reader.pages)
    print(f"\nSending chunk to Nova: {chunk_pages} pages, {len(chunk_bytes)} bytes")
    
    messages = [{
        "role": "user",
        "content": [{
            "document": {
                "format": "pdf",
                "name": f"chunk_{start_page}",
                "source": {"bytes": chunk_bytes}
            }
        }, {
            "text": """Este documento tiene recibos de nomina. Cada página es un recibo de nómina. 
            Analiza SOLO las páginas de este documento y devuelve el número de página, el Trabajador, el Total Devengado y el Liquido a Percibir
            en formato JSON: 
            [{'pagina':'numero_de_pagina', 'nombre': 'trabajador', 'monto': 'total_devengado','liquido': 'liquido_a_percibir'}]"""
        }]
    }]
    
    try:
        response = client.converse(modelId=MODEL_ID, messages=messages, 
                                 inferenceConfig={"maxTokens": 2048, "topP": 0.1, "temperature": 0.3})
        text = response['output']['message']['content'][0]['text']
        
        # Try to parse entire response as JSON first
        try:
            data = json.loads(text)
            print("Loaded entire response as JSON")
        except json.JSONDecodeError:
            # If that fails, extract JSON array from text
            json_start = text.find('[')
            json_end = text.rfind(']') + 1
            print("text:", text)
            print("json_start", json_start)
            print("json_end", json_end)
            
            if json_start != -1 and json_end > json_start:
                json_text = text[json_start:json_end]
                print("Extracted JSON:", json_text)
                data = json.loads(json_text)
            else:
                print("No valid JSON array found")
                return []
        
        print("Parsed data:", data)
        
        # Adjust page numbers
        for record in data:
            if 'pagina' in record:
                record['pagina'] = int(record['pagina']) + start_page - 1
        return data
        
    except Exception as e:
        print(f"Error processing chunk: {e}")
        print(f"Response text: {text}")
    
    return []

def convert_amount_to_number(amount_str):
    """Convert amount string like '3.498,25' or '3,498,25' to float 3498.25"""
    if not amount_str or amount_str == '':
        return 0.0
    
    # Remove currency symbols and spaces
    clean_str = str(amount_str).replace('$', '').replace('€', '').replace(' ', '')
    
    # Get last 3 characters (should be decimal separator + 2 digits)
    if len(clean_str) >= 3:
        last_three = clean_str[-3:]
        # Check if it's decimal format (,XX or .XX)
        if last_three[0] in [',', '.'] and last_three[1:].isdigit():
            # Extract decimals and integer part
            decimal_part = last_three[1:]
            integer_part = clean_str[:-3]
            # Remove all dots and commas from integer part
            integer_part = integer_part.replace(',', '').replace('.', '')
            clean_str = f"{integer_part}.{decimal_part}"
        else:
            # No decimals, just remove all separators
            clean_str = clean_str.replace(',', '').replace('.', '')
    else:
        # Short number, remove separators
        clean_str = clean_str.replace(',', '').replace('.', '')
    
    try:
        return float(clean_str)
    except ValueError:
        print(f"Warning: Could not convert '{amount_str}' to number")
        return 0.0

def consolidate_duplicates(results):
    """Consolidate duplicate names by summing amounts and concatenating page numbers"""
    consolidated = {}
    
    for record in results:
        nombre = record.get('nombre', '').strip()
        pagina = str(record.get('pagina', ''))
        monto = convert_amount_to_number(record.get('monto', ''))
        liquido = convert_amount_to_number(record.get('liquido', ''))
        
        if nombre in consolidated:
            # Add to existing entry
            consolidated[nombre]['monto'] += monto
            consolidated[nombre]['liquido'] += liquido
            consolidated[nombre]['paginas'].append(pagina)
        else:
            # Create new entry
            consolidated[nombre] = {
                'nombre': nombre,
                'monto': monto,
                'liquido': liquido,
                'paginas': [pagina]
            }
    
    # Convert back to list format
    result = []
    for nombre, data in consolidated.items():
        result.append({
            'nombre': data['nombre'],
            'monto': data['monto'],
            'liquido': data['liquido'],
            'paginas': ', '.join(sorted(data['paginas'], key=int))
        })
    
    return sorted(result, key=lambda x: x['nombre'])

# Main execution
with open('/home/ubuntu/NOM_JULIO_IT_E_ITERA.pdf', "rb") as file:
    pdf_bytes = file.read()

chunks = split_pdf_chunks(pdf_bytes, 9)
all_results = []

for chunk in chunks:
    print(f"Processing pages {chunk['start']}-{chunk['end']}")
    results = process_chunk(chunk['bytes'], chunk['start'])
    all_results.extend(results)
    print(all_results)
# Save as JSON
print(json.dumps(all_results, indent=2, ensure_ascii=False))

# Save as CSV
if all_results:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_filename = f"payroll_results_{timestamp}.csv"
    
    with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['pagina', 'nombre', 'monto', 'liquido']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        writer.writeheader()
        for record in all_results:
            # Convert amounts to numbers
            monto_original = record.get('monto', '')
            liquido_original = record.get('liquido', '')
            monto_numerico = convert_amount_to_number(monto_original)
            liquido_numerico = convert_amount_to_number(liquido_original)
            
            writer.writerow({
                'pagina': record.get('pagina', ''),
                'nombre': record.get('nombre', ''),
                'monto': monto_numerico,
                'liquido': liquido_numerico
            })
            
            print(f"Converted monto: '{monto_original}' -> {monto_numerico}")
            print(f"Converted liquido: '{liquido_original}' -> {liquido_numerico}")
    
    print(f"\nDetailed results saved to: {csv_filename}")
    
    # Save consolidated CSV
    consolidated_results = consolidate_duplicates(all_results)
    consolidated_filename = f"payroll_consolidated_{timestamp}.csv"
    
    with open(consolidated_filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['nombre', 'monto_total', 'liquido_total', 'paginas']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        writer.writeheader()
        for record in consolidated_results:
            writer.writerow({
                'nombre': record['nombre'],
                'monto_total': record['monto'],
                'liquido_total': record['liquido'],
                'paginas': record['paginas']
            })
    
    print(f"Consolidated results saved to: {consolidated_filename}")
    print(f"\nConsolidated summary:")
    for record in consolidated_results:
        print(f"  {record['nombre']}: Monto ${record['monto']:.2f}, Liquido ${record['liquido']:.2f} (pages: {record['paginas']})")
else:
    print("\nNo results to save")

print("fin")