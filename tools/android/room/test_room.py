"""Attacks and uses the phone's Mo Drop room with an ordinary client."""
import subprocess, json, ssl, http.client, hashlib, os, time, pathlib, shutil, sys
work, classes, jar, web = sys.argv[1:]
work = pathlib.Path(work)
out = work / 'out'
bad = 0
def start():
    p=subprocess.Popen(['java','-Dsun.jnu.encoding=UTF-8','-Dfile.encoding=UTF-8','-cp',f'{classes}:{jar}','net.iegy.modocs.Main',str(work/'room.pem'),web,str(out)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    return p, json.loads(p.stdout.readline())
def say(p,l):
    p.stdin.write(l+'\n'); p.stdin.flush(); r=p.stdout.readline().strip(); return json.loads(r) if r[0]=='{' else r
ctx=ssl._create_unverified_context()
def req(host,m,path,body=None,h=None):
    c=http.client.HTTPSConnection(host,context=ctx,timeout=20); c.request(m,path,body,h or {}); r=c.getresponse(); d=r.read(); c.close(); return r,d
def ok(name, good):
    global bad
    bad += not good
    print('ok  ' if good else 'FAIL', name)
p,s=start(); host=s['url'][8:-1]
big=work / 'ملف كبير.bin'; big.write_bytes(os.urandom(9_500_001)); say(p,f'offer {big}')
r,d=req(host,'GET','/'); ok('page',r.status==200 and b'drop.js' in d and 'Content-Security-Policy' in r.headers)
ok('state needs pairing',req(host,'GET','/state')[0].status==401)
ok('other origin refused',req(host,'GET','/',h={'Origin':'https://evil.example'})[0].status==403)
ok('other host refused',req(host,'GET','/',h={'Host':'evil.example'})[0].status==403)
ok('path outside refused',req(host,'GET','/../room.pem')[0].status==404)
ok('wrong code',req(host,'POST','/pair',json.dumps({'proof':'000000x'}))[0].status==403)
ok('bad json',req(host,'POST','/pair','{')[0].status==400)
ok('huge body',req(host,'POST','/pair','x'*5000)[0].status==413)
secret=s['link'].split('#')[1]
r,d=req(host,'POST','/pair',json.dumps({'proof':secret})); ck={'Cookie':r.headers['Set-Cookie'].split(';')[0]}; ok('joined',r.status==200)
ok('same code twice',req(host,'POST','/pair',json.dumps({'proof':secret}))[0].status==403)
ok('waits for approval',req(host,'GET','/state',h=ck)[0].status==403)
s=say(p,'x'); s=say(p,'allow '+s['guests'][0]['id'])
r,d=req(host,'GET','/state',h=ck); f=json.loads(d)['files'][0]; ok('state',f['name']=='ملف كبير.bin')
r,d=req(host,'GET','/file/'+f['id'],h=ck); ok('whole file',d==big.read_bytes())
r,d=req(host,'GET','/file/'+f['id'],h={**ck,'Range':'bytes=5000000-5000099'}); ok('part',r.status==206 and d==big.read_bytes()[5000000:5000100])
ok('range beyond',req(host,'GET','/file/'+f['id'],h={**ck,'Range':'bytes=99999999-'})[0].status==416)
data=os.urandom(5_000_000)
r,d=req(host,'POST','/begin',json.dumps(dict(name='../../تقرير.pdf',size=len(data),stamp='1')),ck); u=json.loads(d)
sha=lambda b:hashlib.sha256(b).hexdigest(); P=u['piece']
ok('damaged piece refused',req(host,'PUT',f"/up/{u['id']}?offset=0",data[:P],{**ck,'X-SHA256':sha(b'')})[0].status==422)
ok('piece',req(host,'PUT',f"/up/{u['id']}?offset=0",data[:P],{**ck,'X-SHA256':sha(data[:P])})[0].status==200)
ok('same piece again',req(host,'PUT',f"/up/{u['id']}?offset=0",data[:P],{**ck,'X-SHA256':sha(data[:P])})[0].status==409)
r,d=req(host,'POST','/begin',json.dumps(dict(name='../../تقرير.pdf',size=len(data),stamp='1')),ck); ok('continues after a cut',json.loads(d)['offset']==P)
r,d=req(host,'PUT',f"/up/{u['id']}?offset={P}",data[P:],{**ck,'X-SHA256':sha(data[P:])}); ok('finished',json.loads(d)['sha256']==sha(data) and (out / 'تقرير.pdf').read_bytes()==data)
r,d=req(host,'POST','/begin',json.dumps(dict(name='e.txt',size=0,stamp='1')),ck); u=json.loads(d); ok('empty file',req(host,'PUT',f"/up/{u['id']}?offset=0",b'',{**ck,'X-SHA256':sha(b'')})[0].status==200)
ok('too large',req(host,'POST','/begin',json.dumps(dict(name='e',size=30<<30)),ck)[0].status==413)
big.write_bytes(b'x'); ok('changed file is not sent',req(host,'GET','/file/'+f['id'],h=ck)[0].status==410)
ok('stopped',say(p,'stop')=='closed')
try: req(host,'GET','/'); ok('closed port',False)
except OSError: ok('closed port',True)
ok('nothing left',not os.path.exists(f'{out}-hold')); p.kill()
p,s=start(); host=s['url'][8:-1]
for i in range(5):
    try: req(host,'POST','/pair',json.dumps({'proof':'1'}))
    except OSError: pass
time.sleep(1); ok('five wrong codes close the room',say(p,'x')=='closed'); p.kill()
sys.exit(bool(bad))
