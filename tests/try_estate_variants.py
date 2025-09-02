import os
import sys
import json
from dotenv import load_dotenv
import requests
from urllib.parse import quote_plus

load_dotenv(r'c:/Users/LAPTECH/hause_agent_naija/.env')
KEY = os.getenv('ESTATE_INTEL_API_KEY')
if not KEY:
    print('No ESTATE_INTEL_API_KEY found in .env')
    sys.exit(1)

query = 'Lagos'
safe_q = quote_plus(query)

base_variants = [
    (f'https://api.estateintel.com/listings?search={safe_q}', 'Authorization'),
    (f'https://api.estateintel.com/v1/listings?search={safe_q}', 'Authorization'),
    (f'https://api.estateintel.com/search?query={safe_q}', 'Authorization'),
    (f'https://api.estateintel.com/listings?search={safe_q}', 'X-API-Key'),
]

print('Trying', len(base_variants), 'variants')

for url, auth_mode in base_variants:
    headers = {}
    if auth_mode == 'Authorization':
        headers['Authorization'] = f'Bearer {KEY}'
    else:
        headers['X-API-Key'] = KEY
    headers['Accept'] = 'application/json'

    print('\n---')
    print('URL:', url)
    print('Auth mode:', auth_mode)

    try:
        r = requests.get(url, headers=headers, timeout=10)
        ct = r.headers.get('Content-Type','')
        print('Status:', r.status_code, 'Content-Type:', ct)
        body_snippet = ''
        try:
            j = r.json()
            print('JSON keys:', list(j.keys())[:10])
        except Exception:
            body_snippet = r.text[:500]
            print('Body snippet (raw):', body_snippet.replace('\n',' '))
    except Exception as e:
        print('Request failed:', str(e))

print('\nDone')
