#!/usr/bin/env python3
"""§350b 按**行号**替换 build_state_map 的循环体（避免行尾/缩进失配）。"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

SCRIPT = r'D:\azurlane-assetbundle-toolkit\scripts\build_motion_chain_map.py'

NEW_BODY = [
    "    by_group = {}",
    "    # 🔴 2026-11-06（§350）**真源优先，曲线兜底**",
    "    #    ## 缺陷（本轮最后一层）",
    "    #    ```",
    "    #    原实现只用「曲线末值」（abs(c['end'])>0.5）",
    "    #    实测 lafeiii_3/touch_drag3/touch_drag1：",
    "    #      真源 state_sets = **1**；曲线末值 = **0**",
    "    #    => state_set_by_group 里没有它 => 前端 captureActionState 钉不进去 => pin 表空",
    "    #    => 那个模型的 const 档永远验不了",
    "    #    ```",
    "    #    ## 两份数据的本质差异",
    "    #    ```",
    "    #    `listener_data.change` = 游戏**显式**的状态转移意图（权威）",
    "    #    `曲线末值`             = 动画曲线的终点（推断）",
    "    #    => 它们可以不一致（动画没画到位、但有状态意图）",
    "    #    => 与前端既定策略一致：「真源优先，推断兜底」",
    "    #    ```",
    "    true_ss, _rel = build_true_state_sets(model)",
    "    for group, curves in full_by_group.items():",
    "        values = {}",
    "        # (1) 真源优先：`change` 里明确表态的（含 0 => 显式擦除也是状态）",
    "        for p, v in (true_ss.get(group) or {}).items():",
    "            try:",
    "                values[p] = round(float(v), 4)",
    "            except Exception:",
    "                pass",
    "        # (2) 曲线兜底：真源没表态的参数，用曲线末值（只收非零，避免把'普通 0 填充'当关闭）",
    "        for p in action:",
    "            if p in values:",
    "                continue",
    "            c = curves.get(p)",
    "            if c and abs(c['end']) > 0.5:",
    "                values[p] = round(c['end'], 4)",
    "        if values:",
    "            by_group[group] = values",
    "    return params, by_group",
]


def main():
    before = hashlib.md5(io.open(SCRIPT, 'rb').read()).hexdigest()
    lines = io.open(SCRIPT, encoding='utf-8', newline='').read().split('\n')
    if any('true_ss, _rel = build_true_state_sets' in l for l in lines):
        print('⊘ 已改')
        return 0

    # 找 `by_group = {}` 与它后面的 `return params, by_group`
    si = None
    for i, l in enumerate(lines):
        if l.strip() == 'by_group = {}':
            si = i
            break
    if si is None:
        print('✗ 找不到 by_group = {}')
        return 1
    ei = None
    for k in range(si, min(si + 20, len(lines))):
        if 'return params, by_group' in lines[k]:
            ei = k
            break
    if ei is None:
        print('✗ 找不到 return params, by_group')
        return 1
    print(f'替换 L{si+1} ~ L{ei+1}（{ei-si+1} 行）')
    tail = '\r' if lines[si].endswith('\r') else ''
    lines[si:ei + 1] = [s + tail for s in NEW_BODY]

    out = '\n'.join(lines)
    if hashlib.md5(io.open(SCRIPT, 'rb').read()).hexdigest() != before:
        print('✗ 写前变了')
        return 2
    io.open(SCRIPT, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改  md5 {before} -> {hashlib.md5(out.encode()).hexdigest()[:8]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())