#!/usr/bin/env python3
"""S725 扫出所有需要改的「采样间隔」判据（P0-① 的第一步：先摸清面）。

## 判据（审核）
```
帧间隔实测 294.8ms ⇒ 任何"连续 N 次相同/变化"的判据，
间隔必须 >= 2 x 帧间隔 = 600ms
⇒ 要扫两类：
  ① 硬编码的 time.sleep(0.15) / sleep(150) / 150ms
  ② 轮询循环里的 sleep 值
```

## 本脚本只报告，不改
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
DIAG = os.path.join(ROOT, 'scripts', 'diag')

# 需要关注的间隔关键字（毫秒或秒）
PAT_SEC = re.compile(r'time\.sleep\(\s*0\.(0[0-9]|1[0-9]|2[0-9]|3[0-9]|4[0-5])\s*\)')
PAT_MS = re.compile(r'(?:sleep|t)\(\s*(?:150|200|250|300|350|400|450|500)\s*\)')
# 环境变量
PAT_ENV = re.compile(r'(SAMPLE_GAP|SETTLE_GAP|GAP_MS)\s*')


def main():
    files = sorted(f for f in os.listdir(DIAG) if f.endswith('.py'))
    print('=' * 96)
    print('S725 采样间隔扫描（%d 个脚本）' % len(files))
    print('=' * 96)
    hits = []
    for f in files:
        p = os.path.join(DIAG, f)
        try:
            lines = io.open(p, encoding='utf-8', errors='ignore').read().split('\n')
        except Exception:
            continue
        fh = []
        for i, l in enumerate(lines):
            st = l.strip()
            if st.startswith('#'):
                continue
            if PAT_SEC.search(l) or PAT_MS.search(l):
                fh.append((i + 1, st[:78]))
        if fh:
            hits.append((f, fh))
    print('命中 %d 个脚本' % len(hits))
    total = 0
    for f, fh in hits:
        print('')
        print('  ### %s（%d 处）' % (f, len(fh)))
        for ln, code in fh[:8]:
            print('    L%-5d %s' % (ln, code))
        if len(fh) > 8:
            print('    … 还有 %d 处' % (len(fh) - 8))
        total += len(fh)
    print('')
    print('=' * 96)
    print('合计 **%d 处**需要评估（不是全部都要改：') 
    print('  · 「等固定时长让动作播完」⇒ 与帧率无关，可保留')
    print('  · 「连续 N 次相同/变化」的采样间隔 ⇒ **必须 >= 600ms**')
    print('  · 「读一次稳定值」⇒ 只需跨 1 帧 = 300ms')
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())