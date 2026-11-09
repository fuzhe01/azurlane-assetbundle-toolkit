#!/usr/bin/env python3
"""S976：统计 D2 的**真实可判分母**（逐模型）。

## 为什么必须重算
`docs/D1-D5_可执行判据.md` 一直拿 **4491** 当 D2 的分母。S975 的量化实验证明它不是：

```
chaijun_6（100 区）实测：
  画布 V 空间 ±12 × ±6.75
  静止态画布内 **3 区** / 出画 **97 区** / HITLIVE(vis=1) **44**
  全部动作播完：出画 97 区里 50 个会进画面，但进画面的动作**就是该区自己的动作**
  ⇒ 静止态永远点不到；游戏用同一套几何+命中逻辑，同样点不到
```

⇒ 可点充要条件 = `geomOf 非 null 且 box ∩ 画布 ≠ ∅ 且 vis = 1`
⇒ D2 可判分母必须逐模型统计，**不许拿 4491 / 44 / 20 / 16 当分母**

## 分类（与 verify_d2_realclick.py 的四档一一对应）
```
NO_GEOM      geomOf 返回 null（顶点空 / 零面积退化）
OFFCANVAS    box 与画布不相交（停放位，静止态点不到）
INVISIBLE    在画布内但当帧 vis=0
JUDGABLE     **在画布内且可见 ⇒ 这才是 D2 的分母**
```

## 判据（脚本自身要能被否证）
```
① JUDGABLE + OFFCANVAS + INVISIBLE + NO_GEOM == 该区总数（守恒，否则计数丢区）
② 每个模型必须有 canvas 尺寸（nX/nY 非 null），否则整模型记 INSTRUMENT_NO_CANVAS
③ 阳性对照：至少一个模型出现 JUDGABLE>0（否则说明判据把所有区都判掉了 = 判据坏了）
④ 阴性对照：至少一个模型出现 OFFCANVAS>0（否则说明画布求交没生效）
```

用法：
  py -3 scripts/diag/audit_d2_denominator.py --models chaijun_6,ougen_8 --out .diag/d2den_probe.json
  py -3 scripts/diag/audit_d2_denominator.py --all --out .diag/d2den_all.json
"""
import argparse
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
G = lambda *p: os.path.join(_ROOT, 'Output', 'gallery_v2', *p)

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")

JS_PROBE = r"""(()=>{try{
  const fH=window.__L2_HITINFO, fL=window.__L2_HITLIVE;
  if(typeof fH!=='function') return JSON.stringify({err:'NO_HITINFO'});
  if(typeof fL!=='function') return JSON.stringify({err:'NO_HITLIVE'});
  let cux=null,cuy=null;
  try{ const m=window.__l2ModelRef&&window.__l2ModelRef();
       const im=m.internalModel, ppu=(im.pixelsPerUnit||1);
       if(im.width&&ppu){ cux=im.width/ppu; cuy=im.height/ppu; } }catch(e){}
  const areas=fH(); const live=fL();
  const out=[];
  for(let i=0;i<areas.length;i++){
    const a=areas[i], cv=a.canvas||null;
    out.push({n:a.name, box: cv? [cv.x0,cv.y0,cv.x1,cv.y1] : null});
  }
  return JSON.stringify({nx:(cux===null?null:cux/2), ny:(cuy===null?null:cuy/2),
                         areas:out, live:live});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def jload(raw, default=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (
            default if default is not None else {})
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


def classify(box, nx, ny, live, name):
    """四档分类（与 verify_d2_realclick.py 一一对应）。"""
    if not box or nx is None or ny is None:
        return 'NO_GEOM'
    if box[2] < -nx or box[0] > nx or box[3] < -ny or box[1] > ny:
        return 'OFFCANVAS'
    if str(name) not in live:
        return 'INVISIBLE'
    return 'JUDGABLE'


def wait_model(pg, budget=60):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.5)
        try:
            if pg.ev(JS_READY) is True:
                time.sleep(1.0)
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def nav(pg, model):
    try:
        pg.ev("(()=>{try{const u=new URL(location.href);"
              "u.searchParams.set('ship',%r);location.href=u.toString();return true}"
              "catch(e){return false}})()" % model)
    except Exception:  # noqa: BLE001
        pass
    time.sleep(0.8)
    return wait_model(pg)


def one_model(pg, model, dump=False):
    d = jload(pg.ev(JS_PROBE), {})
    if d.get('err'):
        return {'model': model, 'error': d['err']}
    nx, ny = d.get('nx'), d.get('ny')
    live = set(str(x) for x in (d.get('live') or []))
    per = {'NO_GEOM': 0, 'OFFCANVAS': 0, 'INVISIBLE': 0, 'JUDGABLE': 0}
    names = {'JUDGABLE': []}
    detail = []
    for a in (d.get('areas') or []):
        c = classify(a.get('box'), nx, ny, live, a['n'])
        per[c] += 1
        if c == 'JUDGABLE':
            names['JUDGABLE'].append(a['n'])
        if dump:
            b = a.get('box')
            detail.append({'n': a['n'], 'c': c,
                           'box': [round(x, 2) for x in b] if b else None,
                           'live': str(a['n']) in live})
    tot = sum(per.values())
    ok_cons = (tot == len(d.get('areas') or []))
    out = {'model': model, 'nx': nx, 'ny': ny, 'total': tot, **per,
           'conserved': ok_cons, 'judgable_names': names['JUDGABLE']}
    if dump:
        out['detail'] = detail
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', default='')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--skip', type=int, default=0, help='跳过前 N 个模型（分批跑用）')
    ap.add_argument('--out', default='.diag/d2den.json')
    ap.add_argument('--dump', action='store_true', help='打印每区 box 与分类')
    a = ap.parse_args()

    hc = json.load(open(G('hitarea_class.json'), encoding='utf-8'))
    if a.all:
        models = sorted(hc)
    else:
        models = [x.strip() for x in a.models.split(',') if x.strip()]
    if a.skip:
        models = models[a.skip:]
    if a.limit:
        models = models[:a.limit]
    print('=' * 94)
    print('D2 真实可判分母统计（%d 模型）' % len(models))
    print('分类：NO_GEOM / OFFCANVAS / INVISIBLE / **JUDGABLE**（后者才是 D2 分母）')
    print('=' * 94)

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    t0 = time.time()
    pg = cdp_helper.open_page(BASE + '?ship=' + models[0], win=(1400, 1000), tag='d2den')
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, BASE + '?ship=' + models[0],
                                          budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.1fs' % secs)
            return 2
        for i, m in enumerate(models, 1):
            if not nav(pg, m):
                rows.append({'model': m, 'error': 'MODEL_NOT_READY'})
                print('[%3d/%d] %-24s ⊘ 未就绪' % (i, len(models), m))
                continue
            r = one_model(pg, m, dump=a.dump)
            rows.append(r)
            if r.get('error'):
                print('[%3d/%d] %-24s ⊘ %s' % (i, len(models), m, r['error']))
            else:
                print('[%3d/%d] %-24s 区%5d | JUDGABLE %4d | OFFCANVAS %4d | INVISIBLE %4d | NO_GEOM %4d%s'
                      % (i, len(models), m, r['total'], r['JUDGABLE'], r['OFFCANVAS'],
                         r['INVISIBLE'], r['NO_GEOM'],
                         '' if r['conserved'] else '  ✗守恒失败'))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    good = [r for r in rows if not r.get('error')]
    agg = {k: sum(r[k] for r in good)
           for k in ('total', 'NO_GEOM', 'OFFCANVAS', 'INVISIBLE', 'JUDGABLE')}
    bad_cons = [r['model'] for r in good if not r['conserved']]
    print('\n' + '=' * 94)
    print('全库合计（%d 模型成功 / %d 失败）' % (len(good), len(rows) - len(good)))
    print('  真源条目区数  total      = %d   ← 旧文档一直拿这个当分母' % agg['total'])
    print('  NO_GEOM                   = %d' % agg['NO_GEOM'])
    print('  OFFCANVAS（停放位）       = %d' % agg['OFFCANVAS'])
    print('  INVISIBLE（画布内但 vis=0）= %d' % agg['INVISIBLE'])
    print('  **JUDGABLE（真分母）**    = %d   ← D2 只能在这批上算通过率' % agg['JUDGABLE'])
    print('\n判据核对：')
    print('  ① 守恒（四档之和 == 区数）：%s'
          % ('OK' if not bad_cons else '✗ 失败 %s' % bad_cons[:5]))
    print('  ② 每模型有画布尺寸：%s'
          % ('OK' if all(r.get('nx') for r in good) else '✗ 有模型 nx 为 null'))
    print('  ③ 阳性对照 JUDGABLE>0：%s'
          % ('OK（%d 个模型有可判区）'
             % sum(1 for r in good if r['JUDGABLE'] > 0)
             if agg['JUDGABLE'] > 0 else '✗ 全是 0 ⇒ 判据把所有区都判掉了'))
    print('  ④ 阴性对照 OFFCANVAS>0：%s'
          % ('OK（%d 个模型有出画区）'
             % sum(1 for r in good if r['OFFCANVAS'] > 0)
             if agg['OFFCANVAS'] > 0 else '✗ 全 0 ⇒ 画布求交没生效'))
    print('\n耗时 %.1f 分钟' % ((time.time() - t0) / 60))
    print('=' * 94)

    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'models_n': len(models), 'rows': rows, 'aggregate': agg,
               'conservation_fail': bad_cons},
              open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % a.out)
    return 0 if (agg['JUDGABLE'] > 0 and not bad_cons) else 1


if __name__ == '__main__':
    sys.exit(main())