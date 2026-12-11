import re,sys,subprocess,tempfile,os
p='gallery_src/index.html'
s=open(p,encoding='utf-8').read()
blocks=re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', s, re.S|re.I)
print('blocks=',len(blocks))
bad=0
for i,b in enumerate(blocks):
    t=tempfile.NamedTemporaryFile('w',suffix='.js',delete=False,encoding='utf-8')
    t.write(b); t.close()
    r=subprocess.run(['node','--check',t.name],capture_output=True,text=True)
    if r.returncode!=0:
        bad+=1
        print('--- block',i,'FAIL ---')
        print(r.stderr[:1500])
    os.unlink(t.name)
print('syntax bad blocks =',bad)
