"""分析 4 个 build_* 的写入目标与顺序依赖，决定是否/如何入管线。

## 已知
```
build_cg_slots.py                  → cg_slots.json + index.json
build_map_state_sets.py            → ship_l2d_map.json（MAP_P）
build_state_set_from_interaction.py→ motion_chain.json（MCP）
build_talisman_state.py            → motion_chain.json（MCP）

后两个都写 motion_chain.json，而管线里已有：
  build_motion_chain_map.py   （重写整个文件）
  build_clip_state_carry.py   （追加 clip_state_carry + gated_params）
  split_big_configs.py        （分片）

⇒ 若把 state_set / talisman 也加进去，必须排在 clip_state_carry 之后、
   split 之前。否则会被 build_motion_chain_map 覆盖，或分片拿到旧数据。
```

## 本脚本
读它们的写入细节 + 是否有幂等保证，给出安全的插入位置建议。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

FILES = {
    'build_cg_slots.py': 'cg_slots.json',
    'build_map_state_sets.py': 'ship_l2d_map.json',
    'build_state_set_from_interaction.py': 'motion_chain.json',
    'build_talisman_state.py': 'motion_chain.json',
}

print('=== 每个脚本的写盘方式（是否 load→改→整文件写回） ===')
for n, prod in FILES.items():
    p = os.path.join(ROOT, 'scripts', n)
    s = io.open(p, encoding='utf-8', errors='replace').read()
    lines = s.split('\n')
    print()
    print('--- %s → %s ---' % (n, prod))

    # 找 load
    loads = [(i + 1, l.strip()[:90]) for i, l in enumerate(lines)
             if 'json.load' in l or 'json.loads' in l]
    writes = [(i + 1, l.strip()[:90]) for i, l in enumerate(lines)
              if re.search(r"io\.open\([^)]*['\"]w['\"]", l)]
    print('  load 点: %d 处' % len(loads))
    for ln, t in loads[:2]:
        print('    L%-5d %s' % (ln, t))
    print('  write 点: %d 处' % len(writes))
    for ln, t in writes[:2]:
        print('    L%-5d %s' % (ln, t))

    # 是否有破坏性默认值（无参就写）
    if re.search(r"if\s+not\s+args\.(write|apply)", s) or '--write' in s:
        print('  ⚠️ 有 --write 开关（默认可能不写）')

    # 检查是否幂等（重复跑两次结果相同）
    idem = 'setdefault' in s or 'sort' in s
    print('  幂等线索（setdefault/sort）:', idem)

print()
print('=' * 74)
print('=== 管线里的 motion_chain.json 写入链（当前）===')
print('=' * 74)
up = io.open(os.path.join(ROOT, 'scripts', 'update_pipeline.py'),
             encoding='utf-8', errors='replace').read()
lines = up.split('\n')
for i, l in enumerate(lines, 1):
    if 'motion_chain' in l and "'" in l:
        print('  L%-6d %s' % (i, l.strip()[:100]))
    elif re.search(r"build_(state_set|talisman|map_state)", l):
        print('  L%-6d %s' % (i, l.strip()[:100]))

print()
print('=== 结论建议 ===')
print('''
  build_cg_slots.py   → cg_slots.json 是独立产物，无冲突 ⇒ 可加在任何位置
  build_map_state_sets.py → ship_l2d_map.json，管线里已有 build_ship_l2d_map.py
                            需确认是「补充」还是「重写」
  build_state_set_from_interaction.py → motion_chain.json，与 clip_state_carry 同文件
  build_talisman_state.py             → motion_chain.json，同上
                        ⇒ 必须排在 build_clip_state_carry 之后、split 之前
                        ⇒ 否则被覆盖 / 分片拿到旧数据
''')