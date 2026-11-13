"""G4b2/G5c3/G5c4 数据链载荷验证：确认 4 行的 at 字段在页面运行时**可达**。

## 为什么只验「数据可达」而不实现语义
这三项共 4 行（at.reset×2 / at.const_fit×1 / at.delta×1），
真源 `live2ddrag.lua` 对这三个键的**逐条消费语义**在本项目文档/反编译文本里
没有确凿摘录（已穷搜 TROUBLESHOOTING / WORKFLOWS / archive / spec / port_manifest）。
按 objective「全程读载荷验证，不靠猜」，不臆造实现，而是把可证的那半钉死：
  · 导出器 `build_ship_l2d_map.py` 保留 action_trigger 全量到 `at`
  · `__l2ActionFor` / `__l2Rows` 把 `at` 透传到运行时
  ⇒ 数据链完整，缺的是「消费层」；下轮接手只需补消费分支，不必重查数据链。

## 判据（DoD 6.5：读返回值，不读状态标签）
阳性：页面 `__l2Rows()` 里能定位到这 4 行，且 `at` 对象含对应键与期望值
阴性：不存在的键不应出现在其它行（防止「全表恒带所有键」的假绿）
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
fails, oks = [], []


def chk(name, cond, detail=''):
    (oks if cond else fails).append(name)
    print('  %s %s %s' % ('✅' if cond else '❌', name, detail))


def evj(pg, js):
    r = pg.ev(js)
    try:
        return json.loads(r) if isinstance(r, str) else r
    except Exception:
        return {'_raw': str(r)[:400]}


# 期望：模型 → (键, 期望值, draw)
EXPECT = [
    ('daofeng_5',    'reset',      1,                     'TouchDrag2'),
    ('daofeng_5_hx', 'reset',      1,                     'TouchDrag2'),
    ('ailunsamuna_3','const_fit',  [{'idle': 0, 'target': 0}, {'idle': 1, 'target': 1}], ''),
    ('wuzang_3',     'delta',      5,                     'TouchDrag2'),
]


def rows_of(pg, key):
    """打开模型后读页面 __l2Rows()（真源行的运行时投影）。"""
    js_open = """(async()=>{ try{
      const key=%s;
      let ship=null, sk=null;
      for(const s of GALLERY.ships){
        const k=s.skins.find(x=>x.key===key);
        if(k && s.live2dSkins.includes(key)){ ship=s; sk=k; break; }
      }
      if(!sk) return JSON.stringify({err:'no skin'});
      if(typeof stopLive2D==='function') stopLive2D();
      await renderLive2D(ship, sk);
      await new Promise(r=>setTimeout(r,2200));
      const rr=(window.__l2Rows&&window.__l2Rows())||[];
      return JSON.stringify({ok:true, n:rr.length, rows:rr});
    }catch(e){ return JSON.stringify({err:String(e).slice(0,200)}); } })()""" % json.dumps(key)
    return evj(pg, js_open)


def main():
    pg = cdp_helper.open_page(BASE + '/index.html', win=(1400, 1000), tag='g4b')
    try:
        ok = False
        for _ in range(40):
            time.sleep(1.5)
            st = pg.ev("(typeof window.GALLERY!=='undefined' && typeof openShip==='function')?'ready':'no'")
            if st == 'ready':
                ok = True
                break
        chk('D0 页面就绪', ok)
        if not ok:
            return 1

        for mk, key, want, draw in EXPECT:
            r = rows_of(pg, mk)
            chk('D1 %s 模型打开' % mk, r.get('ok') is True, 'n=%s' % r.get('n'))
            if not r.get('ok'):
                continue
            rows = r.get('rows') or []
            hit = None
            for x in rows:
                at = (x or {}).get('at') or {}
                if key in at and (x.get('draw') or '') == draw:
                    hit = at
                    break
            chk('D2 %s at.%s 运行时可达' % (mk, key),
                hit is not None and json.dumps(hit.get(key)) == json.dumps(want),
                'got=%s' % (hit.get(key) if hit else None))

        # 阴性：随机一条普通行不应凭空带上这三个键
        r = rows_of(pg, 'ougen_8')
        rows = r.get('rows') or []
        leaked = [x.get('draw') for x in rows
                  if isinstance((x or {}).get('at'), dict)
                  and any(k in x['at'] for k in ('reset', 'const_fit', 'delta'))]
        chk('D3 阴性：普通模型不带这三个键', len(leaked) == 0,
            'leaked=%s' % leaked[:4])

        print('\n' + '=' * 60)
        print('通过 %d / 共 %d' % (len(oks), len(oks) + len(fails)))
        if fails:
            print('失败:', ', '.join(fails))
            return 1
        print('全部通过（数据链完整；消费层缺位如实标注，不臆造语义）')
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
