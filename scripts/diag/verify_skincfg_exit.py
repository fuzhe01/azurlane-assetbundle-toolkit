# -*- coding: utf-8 -*-
"""DoD 6.5：真调用 __skinCfgOf，贴返回值。

阳性：yilishabai_6（有 l2d_ignore_drag=1）⇒ 应返回 {l2d_ignore_drag:1}
阴性：aerbien_3（无该字段）⇒ 应返回 null
"""
import sys, time, json
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

EV = r"""(function(){
  var out={};
  out.hasFn = typeof window.__skinCfgOf;
  try{ out.yilishabai_6 = window.__skinCfgOf('yilishabai_6'); }catch(e){ out.e1=String(e); }
  try{ out.aerbien_3 = window.__skinCfgOf('aerbien_3'); }catch(e){ out.e2=String(e); }
  try{ out.unknown = window.__skinCfgOf('__no_such__'); }catch(e){ out.e3=String(e); }
  return JSON.stringify(out);
})()"""


def run(model):
    pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}',
                              win=(1400, 900), tag='sc')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(10)
        return pg.ev(EV)
    finally:
        try: cdp_helper.release_page(pg)
        except Exception: pass


print('== 在 yilishabai_6 页面读 ==')
r = run('yilishabai_6')
print(r)
try:
    d = json.loads(r) if isinstance(r, str) else r
    ok = (d.get('hasFn') == 'function'
          and isinstance(d.get('yilishabai_6'), dict)
          and d['yilishabai_6'].get('l2d_ignore_drag') == 1
          and d.get('aerbien_3') is None
          and d.get('unknown') is None)
    print('判据（阳性有配置 / 阴性 null）:', 'PASS' if ok else 'FAIL')
except Exception as e:
    print('解析失败', e)
