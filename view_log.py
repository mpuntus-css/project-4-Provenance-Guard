import urllib.request, json

req = urllib.request.Request(
    'http://localhost:5000/log?limit=50',
    method='GET'
)

resp = urllib.request.urlopen(req)
result = json.loads(resp.read())
print('Total audit log entries:', result['total_count'])
print('\nShowing 3 sample entries:\n')

for i, entry in enumerate(result['entries'][-3:]):
    print(f'Entry {i+1}:')
    print(f'  content_id: {entry["content_id"]}')
    print(f'  timestamp: {entry["timestamp"]}')
    print(f'  creator_id: {entry["creator_id"]}')
    print(f'  attribution: {entry["attribution"]}')
    print(f'  confidence: {entry["confidence"]}')
    print(f'  status: {entry["status"]}')
    print()
