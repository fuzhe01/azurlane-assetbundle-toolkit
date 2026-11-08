#!/usr/bin/env python3
"""S754 第 4 步间歇性的定量诊断：抓失败那次的实际数据。

## 已知
```
第1次 第4步 ✅   第2次 第4步 ❌   第3次 未跑到 ⇒ 间歇
已修四层：漂移基线 / 间隔650ms / 循环短路 / 期望更新
```

## 本脚本
```
连跑 interact_verify 5 次，**每次都保留完整 JSON**，
对比失败次与成功次的差异字段：
  · drift（min/max/span/margin）→ 假设 (a) 漂移基线波动
  · geom（gx/gy）→ 假设 (b) 几何变化
  · mode / assert → 失败模式
⇒ 用**数据**而不是猜测定位
```
"""
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
OUT = os.path.join(ROOT, '.diag')


def parse_headclick(txt, model):
    m = re.search(r'=====\s*' + re.escape(model) + r'(.*?)(?=====|\Z)', txt, re.S)
    if not m:
        return None
    body = m.group(1)
    i = body.find('"headClick"')
    if i < 0:
        return None
    j = body.find('{', i)
    depth = 0
    for k in range(j, len(body)):
        if body[k] == '{':
            depth += 1
        elif body[k] == '}':
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(body[j:k + 1])
                except Exception:
                    return None
    return None


def main():
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    rows = []
    print('=' * 92)
    print('S754 第 4 步间歇性诊断（连跑 %d 次）' % N)
    print('=' * 92)
    for i in range(N):
        r = subprocess.run([sys.executable, 'scripts/diag/interact_verify.py'],
                           cwd=ROOT, capture_output=True, text=True,
                           encoding='utf-8', errors='replace',
                           creationflags=0x08000000)
        txt = r.stdout or ''
        hc = parse_headclick(txt, 'aersasi_3')
        rc = r.returncode
        ok = (hc or {}).get('ok')
        print('\n  第%d次: rc=%s  aersasi_3.headClick.ok=%s' % (i + 1, rc, ok))
        if hc:
            print('    mode=%s drift=%s' % (hc.get('mode'), json.dumps(hc.get('drift'))))
            print('    geom=%s' % json.dumps(hc.get('geom')))
            print('    assert=%s' % json.dumps(hc.get('assert'), ensure_ascii=False)[:160])
            print('    played=%r pill=%r' % (hc.get('played'), hc.get('pill')))
            print('    costumeValBefore=%s after=%s moved=%s'
                  % (hc.get('costumeValBefore'), hc.get('costumeValAfter'),
                     hc.get('moved')))
            vt = hc.get('valTrace') or []
            print('    valTrace(前8)=%s' % str(vt[:8])[:150])
        rows.append({'i': i + 1, 'rc': rc, 'ok': ok, 'hc': hc})

    # 对比
    print('')
    print('=' * 92)
    print('跨次数对比（区分假设 a/b）')
    print('=' * 92)
    print('  %-5s %-6s %-10s %-22s %-20s %s'
          % ('次', 'ok', 'mode', 'drift(min/max/span)', 'geom(gx,gy)', 'assert 摘要'))
    for r in rows:
        hc = r['hc'] or {}
        d = hc.get('drift') or {}
        g = hc.get('geom') or {}
        dstr = '%s/%s/%s' % (d.get('min'), d.get('max'), d.get('span'))
        gstr = '%s,%s' % (g.get('gx'), g.get('gy')) if g else '—'
        a = hc.get('assert') or {}
        astr = ','.join('%s=%s' % (k, v) for k, v in list(a.items())[:3])
        print('  %-5s %-6s %-10s %-22s %-20s %s'
              % (r['i'], r['ok'], str(hc.get('mode'))[:10], dstr[:22],
                 gstr[:20], astr[:34]))

    okn = sum(1 for r in rows if r['ok'] is True)
    badn = sum(1 for r in rows if r['ok'] is False)
    print('')
    print('  ⇒ %d 次里：ok=%d / fail=%d' % (N, okn, badn))
    # 假设判别
    drifts = [(r['hc'] or {}).get('drift') or {} for r in rows]
    spans = [d.get('span') for d in drifts if d.get('span') is not None]
    if spans:
        print('  drift.span 集合: %s（极差 %.3f）'
              % ([round(s, 3) for s in spans], max(spans) - min(spans)))
    geoms = [(r['hc'] or {}).get('geom') or {} for r in rows]
    gxs = [g.get('gx') for g in geoms if g.get('gx') is not None]
    if gxs:
        print('  geom.gx 集合: %s' % gxs)
    return 0


if __name__ == '__main__':
    sys.exit(main())