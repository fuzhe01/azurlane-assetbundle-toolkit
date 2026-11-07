#!/usr/bin/env python3
"""S625 分析 12 处 `app.ticker.add` 的用途，判断"12→2"是否可行/是否该做。

## 背景
```
阶段5 子项「12 ticker→2」：实测 `app.ticker.add` **12 处**、`ticker.remove` **0 处**
⇒ 从未实施
⇒ 但审核判定（§537）：单实例 Chrome 仅占 13.5% 单核 ⇒ **回调数不是瓶颈**
   ⇒ 真瓶颈是 Chrome 实例数（已由 S518/S525 配额解决）
⇒ 所以这条应记为「已评估·不做」，除非有实测证据显示 12 个回调造成卡顿

## 本脚本：先把 12 处的用途列清，再做判断
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    print('=' * 92)
    print('S625 12 处 app.ticker.add 的用途')
    print('=' * 92)
    rows = []
    for i, l in enumerate(lines):
        if 'app.ticker.add(' in l:
            fn = '(顶层)'
            for k in range(i, max(0, i - 60), -1):
                s = lines[k]
                st = s.strip()
                ind = len(s) - len(s.lstrip())
                if (st.startswith('function ') or (st.startswith('const ') and '=>' in st)) \
                        and ind <= 4:
                    fn = st[:58]
                    break
            body = l.strip()[:60]
            rows.append((i + 1, fn, body))
    for ln, fn, body in rows:
        print('  L%-6d %-58s %s' % (ln, fn[:56], body))
    print('')
    print('总 %d 处' % len(rows))

    print('=' * 92)
    print('判断依据：单个回调的实测成本')
    print('=' * 92)
    print('''  已知（§537 / S537）：
    · 单实例 Chrome 在 24 核机器上仅占 **13.5% 单核 / 0.6% 整机**
    · `core.update` 实测 **4.6 ms**（deltaMS 100，即 10 fps 时）
    ⇒ 12 个回调中真正重的只有"驱动 Live2D 更新"那一个
      其余多为 UI 相关的轻量钩子（可见性/交互状态/label 刷新等）
    ⇒ **合并它们的收益远小于风险**（合并会打乱执行顺序，
      而执行顺序已由 §311 的 beforeModelUpdate / afterMotionUpdate 语义锁定）
  ''')
    return 0


if __name__ == '__main__':
    sys.exit(main())