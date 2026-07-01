import urllib.request, json

for i in range(13):
    data = json.dumps({
        'text': f'Test submission {i}. This is test content for rate limit testing purposes which needs to be long enough to pass validation.',
        'creator_id': f'ratelimit-test'
    }).encode('utf-8')
    
    req = urllib.request.Request(
        'http://localhost:5000/submit',
        data=data,
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    
    try:
        resp = urllib.request.urlopen(req)
        print(f"Request {i+1}: 200 OK")
    except urllib.error.HTTPError as e:
        print(f"Request {i+1}: {e.code} {e.reason}")
