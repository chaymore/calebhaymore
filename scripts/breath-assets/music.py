import json,sys,base64,urllib.request,os
model,out,prompt=sys.argv[1:4]
body={"model":model,"messages":[{"role":"user","content":prompt}],"modalities":["audio","text"],"stream":True,"audio":{"format":"mp3"} if 'gpt' in model else None}
body={k:v for k,v in body.items() if v is not None}
req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",json.dumps(body).encode(),
    {"Content-Type":"application/json","Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"]})
resp=urllib.request.urlopen(req,timeout=900)
chunks=[];text=[];last=None
for line in resp:
    line=line.decode().strip()
    if not line.startswith('data:'): continue
    d=line[5:].strip()
    if d=='[DONE]': break
    j=json.loads(d); last=j
    for c in j.get('choices',[]):
        dl=c.get('delta',{})
        a=dl.get('audio')
        if a and a.get('data'): chunks.append(a['data'])
        if dl.get('content'): text.append(dl['content'])
        for im in dl.get('images') or []: pass
if not chunks: print("NO AUDIO", ''.join(text)[:500], json.dumps(last)[:600]); sys.exit(1)
data=b''.join(base64.b64decode(c) for c in chunks)
open(out,'wb').write(data); print(out,len(data),(last or {}).get('usage'))
