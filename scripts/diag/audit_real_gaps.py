#!/usr/bin/env python3
"""真实缺口汇总（**唯一口径**：直接读 `l2d_name_map.json` + 清单，不再硬编码）。

## 为什么重写（§301 的教训）
原版把 13 个函数名**硬编码**在脚本里，还写死了状态和说明。
结果每 port 完一个就与映射表脱节——本轮 port 完 `checkActionProfile` /
`updateCircleDrag` / `updateDragsSateData` 之后，它仍报「真缺 3 个」。
**⇒ 判断结论只能有一个来源。** 本版全部从文件读，不写死任何函数名。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
MF = ROOT + r'\docs\spec\l2d_port_manifest.json'


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    mf = json.load(open(MF, encoding='utf-8'))

    # 清单里仍为 todo 的函数（按文件归并）
    todo_by_fn = {}
    for fname, ent in mf['manifest'].items():
        for fn, v in ent.items():
            if v['status'] == 'todo':
                todo_by_fn.setdefault(fn, []).append(fname)

    # 用映射表给每个 todo 定性质
    real, part, unclear, notport = [], [], [], []
    for fn, files in sorted(todo_by_fn.items()):
        v = nm.get(fn)
        if not v:
            unclear.append((fn, files, '映射表里没有它'))
            continue
        kind = v.get('kind')
        impl = v.get('impl')
        why = (v.get('why') or '').strip()
        if kind == 'skip':
            notport.append((fn, why))
        elif kind == 'todo' or impl is None:
            # 映射明确判过：要么是「部分」要么是「场景差异」——看 why 里的关键字
            if '未实现（映射退回）' in why or '**未实现' in why:
                real.append((fn, why))
            else:
                part.append((fn, why))
        else:
            # 有 impl 但清单仍 todo ⇒ 映射表已判 port，清单滞后（应重算清单）
            notport.append((fn, f'映射表已判 port（{impl}），但清单仍 todo ⇒ 需重跑 build_port_manifest'))

    print('=' * 100)
    print('真实缺口汇总（单一口径：映射表 + 清单）')
    print('=' * 100)
    print(f'  清单 todo 函数数: {len(todo_by_fn)}')
    print()

    print(f'【🔴 真缺口（映射明确判"未实现"）】{len(real)} 个')
    for fn, why in real:
        print(f'  · {fn}: {why[:88]}')
    print()

    print(f'【⚠️ 部分实现（主干有、支线缺）】{len(part)} 个')
    for fn, why in part:
        print(f'  · {fn}: {why[:88]}')
    print()

    print(f'【⊘ 不该 port（skip / 已 port 但清单滞后）】{len(notport)} 个')
    for fn, why in notport:
        print(f'  · {fn}: {why[:88]}')
    print()

    if unclear:
        print(f'【? 未定性】{len(unclear)} 个')
        for fn, files, why in unclear:
            print(f'  · {fn} (todo 于 {files}): {why}')
        print()

    print('=' * 100)
    print(f'  结论: **真缺口 {len(real)} 个 / 部分 {len(part)} 个**')
    if not real:
        print('  ⇒ ✅ **没有未实现的机制缺口**')
    print('=' * 100)
    return 0


if __name__ == '__main__':
    sys.exit(main())
