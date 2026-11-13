"""查：点左下/右下角时，onUp 在哪一步提前 return（精简版）。

## 已知
- 左上角 (312,60)  → 播 main_2  ✅
- 左下/右下角      → 组 idle、pill 默认文案 ⇒ 没走到空白分支
- 三处 localHit 都是 null、GetTouchPart 都是 0 ⇒ 不是 `if(_isTouchPart) return` 拦的
- ⇒ 一定在更早处 return（wasPan / downFired / dragDown / splitDown / stateDown / costume）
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
MODEL = os.environ.get('M', 'feiteliekaer_4')

JS = """(()=>{try{
  const X=%d, Y=%d;
  const R={x:X, y:Y};
  R.localHit=(typeof localHit==='function')?localHit(X,Y):null;
  try{ R.hitAll=window.__l2LocalHitAll?window.__l2LocalHitAll(X,Y):null; }catch(e){R.e1=String(e)}
  try{ R.cos=window.__costumeHitAt?String(window.__costumeHitAt(X,Y)):'no-exit'; }catch(e){R.e2=String(e)}
  try{
    const b=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():null)||[];
    R.cosN=b.length;
    R.cosHit=b.filter(function(o){return o&&o.r&&X>=o.r[0]&&X<=o.r[0]+o.r[2]&&Y>=o.r[1]&&Y<=o.r[1]+o.r[3];})
              .map(function(o){return {id:o.id,kind:o.kind,nVis:o.nVis};}).slice(0,4);
  }catch(e){R.e3=String(e)}
  R.touchPart=String(window.__l2GetTouchPart?window.__l2GetTouchPart():'?');
  R.group=(function(){try{const d=window.__l2Type10Dbg();return String(d.group||'')}catch(e){return '?'}})();
  return JSON.stringify(R);
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='er')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.0)
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.5)

        box = jl(pg.ev("""(()=>{const w=document.querySelector('#l2wrap')||document.querySelector('canvas');
          const r=w.getBoundingClientRect();
          return JSON.stringify({l:Math.round(r.left),t:Math.round(r.top),
            w:Math.round(r.width),h:Math.round(r.height)})})()"""), {})
        print('画布: %s' % json.dumps(box, ensure_ascii=False))
        print('（画布底边 y = %d）' % (box['t'] + box['h']))

        for nm, fx, fy in (('左上', 0.02, 0.02), ('左下', 0.02, 0.98),
                           ('右下', 0.98, 0.98), ('下中', 0.5, 0.98),
                           ('上中', 0.5, 0.02), ('正中', 0.5, 0.5)):
            x = int(box['l'] + box['w'] * fx)
            y = int(box['t'] + box['h'] * fy)
            # 先设指针，再读（GetTouchPart 依赖 _lastPointer）
            pg.ev("try{window.__l2SetPointer(%d,%d)}catch(e){}" % (x, y))
            time.sleep(0.1)
            d = jl(pg.ev(JS % (x, y)), {})
            print()
            print('=== %-4s (%4d,%4d) ===' % (nm, x, y))
            print('  localHit=%-16s touchPart=%-3s' %
                  (json.dumps(d.get('localHit'), ensure_ascii=False), d.get('touchPart')))
            print('  hitAll  =%s' % json.dumps(d.get('hitAll'), ensure_ascii=False)[:110])
            print('  costume =%-28s cosN=%s' % (str(d.get('cos'))[:28], d.get('cosN')))
            if d.get('cosHit'):
                print('  cosHit  =%s' % json.dumps(d['cosHit'], ensure_ascii=False)[:130])
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
