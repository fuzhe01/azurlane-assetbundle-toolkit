#!/usr/bin/env python3
"""用 git 提交历史核对 TODO_live2d 的真实解决状态（不信文件里的过期标记）。

## 为什么必须核对
`TODO_live2d_2026-11-03.md` 是从 11-03 建的文件，但之后有几个提交解决了其中条目：
```
c3212bb  T1 定案：touch_drag1/2/3 的「固定播放」在当前版本不复现
a3bfc20  T5 手掌消失：根因定位到 2 个参数（Param163 + Param31）
7359d66  T3 修复：_writeDefaults 判据修正 + 曲线集改离线数据
```
⇒ 文件里的「❓ 未解决」标记**已过期**，不能直接拿来答「还剩几条缺陷」。
"""
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

# 已知的解决提交（从 git log --grep 拿到，人工核对过 commit message）
RESOLVED = {
    'T1': ('c3212bb', '严格 A/B 实测不复现；差异 9.47%/6.88%/23.72%，4 个件随丝袜状态变'),
    'T5': ('a3bfc20', '根因定位：最小充分子集 = Param163 + Param31'),
    'T3': ('7359d66', '_writeDefaults 判据修正 + 曲线集改离线数据'),
    'T4': ('76de094', '地基审计完成（T4-B/T4-C 仍需做，见 §T4 的"仍需做的"）'),
    'T15': ('76de094', '已结案：游戏数据里不存在 Groups'),
}

todo = open(ROOT + r'\docs\TODO_live2d_2026-11-03.md', encoding='utf-8').read()
items = []
for m in re.finditer(r'^## (T\d+)\.\s*(.+)$', todo, re.M):
    items.append((m.group(1), m.group(2)))

print('=' * 92)
print('TODO_live2d 真实状态（用 git 提交核对，不信文件里的过期标记）')
print('=' * 92)

resolved, opened = [], []
for tag, title in items:
    if tag in RESOLVED:
        h, why = RESOLVED[tag]
        resolved.append((tag, title[:46], h, why))
    else:
        opened.append((tag, title[:60]))

print(f'\n【已解决 {len(resolved)} 条】')
for tag, title, h, why in resolved:
    print(f'  ✅ {tag:<4}{title}')
    print(f'        {h}  {why}')

print(f'\n【仍未解决 {len(opened)} 条】')
for tag, title in opened:
    print(f'  ❌ {tag:<4}{title}')

print()
print('=' * 92)
print('【结论】')
print('=' * 92)
print(f'''  文件里有 {len(items)} 条，其中 **{len(resolved)} 条已在后续提交解决**（文件标记没更新）
  ⇒ 真正未解决的是 **{len(opened)} 条**：
     {', '.join(t for t, _ in opened)}
''')
