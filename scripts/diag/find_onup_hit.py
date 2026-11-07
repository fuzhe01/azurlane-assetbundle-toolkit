#!/usr/bin/env python3
"""S644 精确找 onUp 里的「坐标 → 命中」那一段。

## 目标
```
onUp(e) 里最终要：
  ① 从 e.clientX/Y 算 local 坐标
  ② 调 hitAt / localHit
  ③ 按命中结果派发（action / costume / drag）
⇒ 找到这三步的具体行，逐个核对
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    # onUp 起始
    si = None
    for i, l in enumerate(lines):
        if 'const onUp=e=>' in l.strip():
            si = i
            break
    if si is None:
        print('FAIL: onUp 未找到')
        return 1
    # 找 onUp 里的 hitAt / localHit / cosDown 坐标使用
    print('=' * 92)
    print('S644 onUp 内的坐标/命中相关行')
    print('=' * 92)
    pats = ('hitAt', 'localHit', 'P2V', 'clientX', 'clientY', 'cosDown',
            'downX', 'downY', 'lp.x', 'lp.y', 'hits', 'cands')
    for k in range(si, min(si + 700, len(lines))):
        s = lines[k]
        st = s.strip()
        if st.startswith('//') or st.startswith('*'):
            continue
        if any(p in s for p in pats):
            print('  %5d | %s' % (k + 1, s[:104]))
    return 0


if __name__ == '__main__':
    sys.exit(main())