#!/usr/bin/env python3
"""S641 查 `hitAll(mx,my)` 的坐标系 + 产品点击时传进来的是什么。

## 关键疑点
```
`hitAt(mx,my)` → `hitAll(mx,my)` → 内部用 `geomOf(h)` 与点比较
而 `geomOf` 返回的坐标是 **V 空间**（原始顶点坐标）
⇒ 若 `hitAll` 拿 stage 像素 (mx,my) 直接与 V 坐标比 ⇒ **永远不命中**
⇒ 产品点击时传的应该是……必须查
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S641 hitAll 实现 + 点击调用点')
    print('=' * 92)
    # hitAll 定义
    for i, l in enumerate(lines):
        st = l.strip()
        if ('const hitAll=' in st) or ('const hitAll =' in st) \
                or ('hitAll=(' in st):
            print('\n[hitAll 定义] L%d' % (i + 1))
            for k in range(i, min(i + 40, len(lines))):
                print('  %5d | %s' % (k + 1, lines[k][:104]))
            break
    print('')
    print('[hitAt 调用点（谁传 mx,my）]')
    for i, l in enumerate(lines):
        st = l.strip()
        if st.startswith('//') or st.startswith('*'):
            continue
        if ('hitAt(' in st or 'hitAll(' in st) and 'const' not in st:
            for k in range(max(0, i - 3), min(i + 3, len(lines))):
                print('  %5d | %s' % (k + 1, lines[k][:100]))
            print('  ----')
    return 0


if __name__ == '__main__':
    sys.exit(main())