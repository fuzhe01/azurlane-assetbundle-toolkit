"""验证 feiteliekaer_4 的「点空白」为什么不播 main_*。

## 已查实
页面 `index.html:14404-14456` **已实现**真源的空白分支：
```js
if(!name){
    if(_isTouchPart) return;                          // 三位之一不算空白
    if(_cgB && _cgB!=='idle' && _cgB!=='login') return;  // ★ 只有严格 'idle'/'login' 才放行
    const cand=mainIdleGroups();
    if(cand.length){ const h=cand[rnd]; play(h); }
}
```

## 要验证
① feiteliekaer_4 初始进入时 `mm.state.currentGroup` 是什么（是不是 'idle1' 之类）
② `mainIdleGroups()` 返回什么（池子空不空）
③ 若组名不是 'idle' ⇒ 就是「点空白不播」的直接原因
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODELS = ['feiteliekaer_4', 'ougen_8', 'aerbien_3']


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


JS = r"""(()=>{try{
  const d=(typeof window.__l2Type10Dbg==='function')?window.__l2Type10Dbg():null;
  const g=d?String(d.group||''):'(no exit)';
  let pool=null, poolErr=null;
  try{ pool=(typeof window.__l2MainIdleGroups==='function')
        ? window.__l2MainIdleGroups() : '(no exit)'; }catch(e){ poolErr=String(e); }
  const idleSet=(typeof window.__l2IdleSet==='function')?window.__l2IdleSet():null;
  return JSON.stringify({group:g, pool:pool, poolErr:poolErr,
    idleSet:idleSet?idleSet.slice(0,14):null,
    isStrictIdle:(g==='idle'), isLogin:(g==='login')});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def main():
    for m in MODELS:
        print('=' * 84)
        print('### %s' % m)
        pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1400, 1000), tag='f4b')
        try:
            for _ in range(40):
                time.sleep(1.2)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                    break
            time.sleep(2.5)
            print('  刚进入: %s' % json.dumps(jl(pg.ev(JS), {}), ensure_ascii=False)[:300])

            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.8)
            print('  播idle后: %s' % json.dumps(jl(pg.ev(JS), {}), ensure_ascii=False)[:300])

            # 直接问 mainIdleGroups 池子内容（若没出口，用 model3 数据推断）
            r = jl(pg.ev("""(()=>{try{
              const rows=(window.__l2Rows&&window.__l2Rows())||[];
              const m=(window.__l2MotionGroups&&window.__l2MotionGroups())||null;
              return JSON.stringify({motionExit:!!m, n:m?m.length:null,
                mains:m?m.filter(g=>String(g).indexOf('main')===0):null});
            }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})
            print('  motion 组: %s' % json.dumps(r, ensure_ascii=False)[:260])
        finally:
            try:
                pg.close()
            except Exception:
                pass
        print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
