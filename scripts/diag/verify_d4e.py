#!/usr/bin/env python3
"""D4e「无 404」判据实现（S1012）。

## 为什么不用 CDP Network 事件
```
`Page.cmd`（scripts/diag/gallery_ui_shots.py:313-323）只返回 id 匹配的响应：
  while True: r=json.loads(self.ws.recv()); if r.get('id')==mid: return …
⇒ **事件（无 id）会被直接丢弃** ⇒ 走 cmd 订阅事件这条路走不通（除非另开 websocket）
```
## 改用 Resource Timing 的 `responseStatus`（Chrome 109+，W3C RT Level 3）
```
一次 `Runtime.evaluate` 就能读全部资源状态码，不需要事件订阅
实测（woqi_3_hx 首页）：
  total 29 / with_status 29 / bad 1  ← bad 是 favicon.ico 404（浏览器自动请求，属正常）
造一个 `/gallery_v2/__nope_404__.json` 之后：
  bad 2（多出 __nope_404__ 404）⇒ **阴性对照成立**：判据能抓到人为造的 404
```
## 判据
```
排除 favicon.ico（浏览器自动请求，不是产品资源）
其余 responseStatus >= 400 的数量必须为 0（严格，与 docs/D1-D5_可执行判据.md:187 一致）
```

用法：
  py -3 scripts/diag/verify_d4e.py --limit 20
  py -3 scripts/diag/verify_d4e.py --all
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
# 浏览器自动请求，不属于产品资源
IGNORE = ('favicon.ico',)

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_RES = r"""(()=>{try{
  const rs=performance.getEntriesByType('resource');
  const out=[];
  for(const e of rs){
    const s=(typeof e.responseStatus==='number')?e.responseStatus:0;
    out.push({n:e.name, s:s, t:e.initiatorType||''});
  }
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


def models_of(a):
    # d2den_summary.json 的结构是 {aggregate, models_ok, rows:[{model,judgable,...}]}
    # 不是 {judgable: {...}}（2026-11-10 实测，别按名字猜）
    d = json.load(open(os.path.join(_ROOT, '.diag', 'd2den_summary.json'),
                       encoding='utf-8'))
    ms = sorted({r['model'] for r in (d.get('rows') or [])
                 if int(r.get('JUDGABLE') or 0) > 0})
    if a.all:
        return ms
    return ms[:a.limit]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=20)
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--out', default='')
    ap.add_argument('--inject-404', dest='inject404', action='store_true',
                    help='阴性对照：先 fetch 一个不存在的资源，判据必须报 FAIL')
    a = ap.parse_args()

    ms = models_of(a)
    out = a.out or ('.diag/d4e_%s.json' % time.strftime('%Y%m%d_%H%M%S'))
    print('=' * 92)
    print('D4e「无 404」—— Resource Timing responseStatus（排除 %s）' % (IGNORE,))
    print('模型 %d 个' % len(ms))
    print('=' * 92)

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    cur = None
    pg = cdp_helper.open_page(BASE + '?ship=' + ms[0], win=(1400, 1000), tag='d4e')
    try:
        for i, m in enumerate(ms, 1):
            url = BASE + '?ship=' + m
            if m != cur:
                pg.cmd('Page.navigate', {'url': url})
                ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240,
                                                flag='window.GALLERY')
                if not ok:
                    print('[%2d/%d] %-16s ⊘ 未就绪' % (i, len(ms), m))
                    rows.append({'model': m, 'skip': 'NOT_READY'})
                    cur = m
                    continue
                t0 = time.time()
                while time.time() - t0 < 120:
                    time.sleep(0.5)
                    if pg.ev(JS_READY) is True:
                        time.sleep(1.5)
                        break
                cur = m
            else:
                time.sleep(1.0)
            if a.inject404:
                # 阴性对照：造一个 404，判据必须能抓到
                pg.ev("(()=>{try{fetch('/gallery_v2/__nope_404__.json');"
                      "return 1}catch(e){return 0}})()")
                time.sleep(1.5)
            res = jl(pg.ev(JS_RES), [])
            if isinstance(res, dict) or not res:
                print('[%2d/%d] %-16s ⊘ 采集失败 %r' % (i, len(ms), m, str(res)[:60]))
                rows.append({'model': m, 'skip': 'RES_FAIL'})
                continue
            bad = [r for r in res
                   if r.get('s', 0) >= 400
                   and not any(x in str(r.get('n', '')) for x in IGNORE)]
            st = {'model': m, 'total': len(res), 'bad': len(bad),
                  'bad_list': [{'n': b['n'].split('/')[-1], 's': b['s']} for b in bad[:5]],
                  'verdict': 'PASS' if not bad else 'FAIL'}
            rows.append(st)
            print('[%2d/%d] %-16s %3d 资源  bad=%-2d  %s%s'
                  % (i, len(ms), m, len(res), len(bad), st['verdict'],
                     '' if not bad else '  ' + str(st['bad_list'])[:80]))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    ok = [r for r in rows if 'skip' not in r]
    npass = sum(1 for r in ok if r['verdict'] == 'PASS')
    print('\n' + '=' * 92)
    if a.inject404:
        print('  ⚠️ 本轮是**阴性对照**（已人为造 404）⇒ 期望 FAIL，若仍 PASS 则判据无区分力')
    print('D4e 汇总：测到 %d / %d ｜ PASS %d ｜ FAIL %d'
          % (len(ok), len(ms), npass, len(ok) - npass))
    if ok and len(ok) < len(ms):
        print('  ⚠️ %d 个未测到（见 skipped）' % (len(ms) - len(ok)))
    allbad = {}
    for r in ok:
        for b in r.get('bad_list') or []:
            allbad[b['n']] = allbad.get(b['n'], 0) + 1
    if allbad:
        print('  失败资源分布（文件 → 出现模型数）：')
        for k, v in sorted(allbad.items(), key=lambda x: -x[1])[:10]:
            print('    %-40s %d' % (k, v))
    print('=' * 92)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'rows': rows},
              open(os.path.join(_ROOT, out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0 if (len(ok) == len(ms) and npass == len(ok)) else 1


if __name__ == '__main__':
    sys.exit(main())