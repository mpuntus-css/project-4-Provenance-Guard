import json
import urllib.request
import urllib.error

BASE = 'http://127.0.0.1:5000'

samples = [
    {
        'name': 'human',
        'text': 'ok so i finally tried that new ramen place downtown and honestly? underwhelming. the broth was fine but they put WAY too much sodium in it and i was thirsty for like three hours after. my friend got the spicy version and said it was better. probably wont go back unless someone drags me there',
        'creator_id': 'user-human'
    },
    {
        'name': 'ai',
        'text': 'Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment.',
        'creator_id': 'user-ai'
    },
    {
        'name': 'borderline',
        'text': 'I have been thinking a lot about remote work lately. There are genuine tradeoffs, including flexibility and no commute on one side, and isolation and blurred work-life boundaries on the other. Studies show productivity varies widely by individual and role type.',
        'creator_id': 'user-borderline'
    }
]

content_id = None
for sample in samples:
    data = json.dumps({'text': sample['text'], 'creator_id': sample['creator_id']}).encode('utf-8')
    req = urllib.request.Request(BASE + '/submit', data=data, headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read().decode('utf-8'))
    print(sample['name'])
    print(json.dumps(result, indent=2))
    if sample['name'] == 'ai':
        content_id = result['content_id']

if content_id:
    appeal_body = json.dumps({
        'content_id': content_id,
        'creator_reasoning': 'I wrote this myself from personal experience. I am a non-native English speaker and my writing style may appear more formal than typical.'
    }).encode('utf-8')
    req = urllib.request.Request(BASE + '/appeal', data=appeal_body, headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req) as resp:
        appeal_result = json.loads(resp.read().decode('utf-8'))
    print('appeal')
    print(json.dumps(appeal_result, indent=2))

req = urllib.request.Request(BASE + '/log?limit=5', method='GET')
with urllib.request.urlopen(req) as resp:
    log_result = json.loads(resp.read().decode('utf-8'))
print('log')
print(json.dumps(log_result, indent=2))
