from pathlib import Path
import os,json,uuid,time
def notify(root,source,title,message):
 root=Path(root);out=root/'notifications';out.mkdir(parents=True,exist_ok=True)
 payload=dict(id=uuid.uuid4().hex,source=source,title=title,message=message,timestamp=time.time())
 p=out/(payload['id']+'.json');tmp=p.with_suffix('.tmp')
 tmp.write_text(json.dumps(payload,ensure_ascii=False),'utf8');tmp.replace(p)
 return payload
