"""验证：① 表情名是否恢复「表情N」 ② faceOffset 是否生效。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

BAR = r"""(function(){
  var bar=document.getElementById('faceBar');
  if(!bar) return JSON.stringify({err:'NO_BAR'});
  var bs=[];
  bar.querySelectorAll('button[data-f]').forEach(function(b){
    bs.push({f:b.dataset.f, txt:b.textContent.trim(), title:b.title});
  });
  var pill=bar.querySelector('.pill');
  return JSON.stringify({pill:pill?pill.textContent.trim():null, buttons:bs});})()"""

# 找一个有 faceOffset 的皮肤
idx = json.load(open(R + r'\Output\gallery_v2\index.json', encoding='utf-8'))
target = None
for s in idx['ships']:
    for sk in (s.get('skins') or []):
        if sk.get('faceOffset') and sk.get('faces'):
            target = (sk['key'], sk['faceOffset'])
            break
    if target:
        break
print('测试皮肤:', target[0], 'faceOffset=', target[1])
print()

pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={target[0]}',
                          win=(1400, 900), tag='verify2')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(5)
    r = pg.ev(BAR)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {}
    print('faceBar pill:', r.get('pill'))
    print('按钮:')
    for b in (r.get('buttons') or []):
        print(f"  data-f={b['f']:>2s}  text={b['txt']:<8s} title={b.get('title')}")
    # 点第一个表情，看 faceOffset 是否应用
    pg.ev("(function(){var b=document.querySelector('#faceBar button[data-f=\"1\"]');if(b)b.click();return 1})()")
    time.sleep(1.5)
    off = pg.ev("(function(){return JSON.stringify(window.__l2FaceOffsetApplied||null)})()")
    print('\n__l2FaceOffsetApplied:', off)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass