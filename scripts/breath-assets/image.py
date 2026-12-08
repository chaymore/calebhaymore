import json,sys,base64,urllib.request,os
model,out,prompt=sys.argv[1],sys.argv[2],sys.argv[3]
ref=sys.argv[4] if len(sys.argv)>4 else None
ar=os.environ.get('AR','16:9')
content=[{"type":"text","text":prompt}]
if ref:
    b=base64.b64encode(open(ref,'rb').read()).decode()
    mt='image/png' if ref.endswith('png') else 'image/jpeg'
    content.append({"type":"image_url","image_url":{"url":f"data:{mt};base64,{b}"}})
body={"model":model,"messages":[{"role":"user","content":content}],"modalities":["image","text"],
      "image_config":{"aspect_ratio":ar,"image_size":os.environ.get('SIZE','2K')}}
req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",json.dumps(body).encode(),
    {"Content-Type":"application/json","Authorization":"Bearer "+os.environ["OPENROUTER_API_KEY"]})
r=json.load(urllib.request.urlopen(req,timeout=600))
m=r['choices'][0]['message']
imgs=m.get('images') or []
if not imgs: print("NO IMAGE",json.dumps(r)[:800]);sys.exit(1)
u=imgs[0]['image_url']['url'];h,d=u.split(',',1)
ext='png' if 'png' in h else 'jpg'
open(f"{out}.{ext}",'wb').write(base64.b64decode(d))
print(out,ext,r.get('usage',{}).get('cost'))
