#!/usr/bin/env python3
"""S541 核实审核的两处纠正 + 查 wuqi_3 的 moc3 默认值（符号翻转的机械解释）。

## 待核实
```
① 全库 ignore_action 分布（审核说 {0:187, 1:2318}）
② 那 4 行 start_value!=0 的是否**全部** ignore_action=1
③ `ignore_action` 的真源语义（审核说 live2ddrag.lua:236 是"动作播放时忽略拖拽"）
④ **wuqi_3/touch_drag7 的 moc3 默认值** —— 若 = -180 则 S517 是符号翻转直接原因
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
LUA_DIR = r'D:\AzurLaneLuaScripts'


def main():
    rows = json.load(open(RAW, encoding='utf-8'))
    print('=' * 86)
    print('S541 核实审核的两处纠正')
    print('=' * 86)

    # ① ignore_action 分布
    import collections
    c = collections.Counter()
    for k, v in rows.items():
        if not isinstance(v, dict):
            continue
        c[str(v.get('ignore_action'))] += 1
    print('\n[①] 全库 ignore_action 分布: %s' % dict(c))
    tot = sum(c.values())
    for k in c:
        print('     %-5s : %-5d  (%.1f%%)' % (k, c[k], 100 * c[k] / max(1, tot)))

    # ② 4 行 start_value!=0 的 ignore_action
    print('\n[②] start_value!=0 且 mode=1 的 4 行：')
    for k, v in rows.items():
        if not isinstance(v, dict):
            continue
        if v.get('mode') != 1:
            continue
        sv = v.get('start_value')
        if sv in (0, 0.0, None, ''):
            continue
        print('     id=%-12s param=%-14s start=%-6s ignore_action=%-3s '
              'draw=%-14r action_trigger=%r'
              % (k, v.get('parameter'), sv, v.get('ignore_action'),
                 v.get('draw_able_name'),
                 v.get('action_trigger')))

    # ③ ignore_action 在 lua 里的用法
    print('\n[③] ignoreAction 在 lua 源码里的用法：')
    found = 0
    if os.path.isdir(LUA_DIR):
        for root_, _dirs, files in os.walk(LUA_DIR):
            for f in files:
                if not f.endswith('.lua'):
                    continue
                p = os.path.join(root_, f)
                try:
                    txt = open(p, encoding='utf-8', errors='ignore').read()
                except Exception:
                    continue
                for m in re.finditer(r'[^\n]*ignoreAction[^\n]*', txt):
                    ln = txt[:m.start()].count('\n') + 1
                    print('     %s:%d  %s' % (f, ln, m.group(0).strip()[:88]))
                    found += 1
                    if found >= 8:
                        break
                if found >= 8:
                    break
            if found >= 8:
                break
    if not found:
        print('     （未找到 lua 目录或未命中）')

    # ④ wuqi_3/touch_drag7 的 moc3 默认值
    print('\n[④] moc3 默认值（从已导出表查）：')
    mp = os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_params.json')
    if os.path.isfile(mp):
        moc = json.load(open(mp, encoding='utf-8'))
        have = set(moc.get('wuqi_3') or [])
        print('     wuqi_3 有 touch_drag7: %s' % ('touch_drag7' in have))
    # 默认值需要运行时读（moc3_params 只有名字）⇒ 改用真源的 range 推断
    print('     真源 wuqi_3/touch_drag7: range=[-180,180], start_value=180')
    print('     ⚠️ moc3 默认值需运行时读 core.getParameterDefaultValue —— 见探针')

    print('')
    print('=' * 86)
    print('⇒ 若 [③] 显示 ignoreAction 只在 startDrag 里用 ⇒ 审核的语义纠正成立，')
    print('   我的 S536 分类（用 ignore_action 判"动作不该动它"）**前提错了**')
    print('=' * 86)
    return 0


if __name__ == '__main__':
    sys.exit(main())