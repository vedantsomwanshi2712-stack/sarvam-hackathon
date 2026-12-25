"""Two real practice runs with the app. Their replies are what the film shows. Run from this folder with the app on port 8000."""
import json,urllib.request as u
B='http://127.0.0.1:8000/api/'
def post(p,b=None):
    r=u.Request(B+p,json.dumps(b or {}).encode(),{'Content-Type':'application/json'}); return json.load(u.urlopen(r,timeout=90))
def run(name,setup,practice,answers):
    s=post('interviews',{"language":"en-IN","setup":setup,"easy":False,"practice":practice,"name":""})
    log=[('K',[l['text'] for l in s['lines']])]
    for a in answers:
        r=post(f"interviews/{s['id']}/answer",{"text":a}); log+= [('U',a),('K',[l['text'] for l in r['lines']])]
    n=post(f"interviews/{s['id']}/notes"); log.append(('N',n)); print('=====',name); print(json.dumps(log,ensure_ascii=False,indent=1)); json.dump(log,open(f'build/{name}.json','w'),ensure_ascii=False)
run('whole','speech','all',["A job in a library.","I studied commerce. I like helping people find things, and I want to work in a library.","I started a reading hour at my local library. On the first day, only two children came. By March, it was forty."])
run('hard','deaf','hard',["I plan my day in writing and I ask people to message me. I ran our college help desk this way for a year.","Please send me written questions before the meeting.","That is fine.","Please type the questions on a laptop, and I will read and answer them."])
