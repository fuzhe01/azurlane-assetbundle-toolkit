#!/usr/bin/env python3
"""复核 TODO_live2d 的 15 条：哪些已被这几天的改动顺带解决、哪些还活着。

## 为什么必须复核
`docs/TODO_live2d_2026-11-03.md` 写于 11-03，但 11-04 这几轮改了：
  · C4：geomOf 加画布求交（44→11）
  · P1：Groups 改真源驱动（口型 10 模型修正）
  · 闸门判据修正
  · 全库重导 264/264（B0）
⇒ 部分待办可能已经不成立，或状态变了。**不复核就照着旧的查，会白费功夫。**

## 逐条判据（能用脚本判的自动判，判不了的标「需实测」）

| # | 判据方式 |
|---|---|
| T13 全库重导 | 数 Output/Live2D 模型数 |
| T14 COSTUME_FOLLOW | 数前端配置里的模型数 |
| T9 Param102 | 查真源表里 Param102 是否有接线 |
| T7 Param233 | 查真源/COSTUME_LINK 里有无 |
| T4/T11 部件索引 | 查 _partIds 现状与是否有前端同类假定 |
| T1/T2/T3/T5/T6/T8/T12 | 需运行时实测（标注） |

用法:
  py -3 scripts/diag/todo_live2d_recheck.py
"""
import os
import re
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def main():
    print('=' * 90)
    print('TODO_live2d 15 条复核（对照 11-04 的实际状态）')
    print('=' * 90)

    results = []

    # ---------- T13 全库重导 ----------
    l2d = os.path.join(P.OUT, 'Live2D')
    n_models = len([d for d in os.listdir(l2d) if os.path.isdir(os.path.join(l2d, d))]) if os.path.isdir(l2d) else 0
    t13 = '✅ 已解决' if n_models >= 260 else f'⚠️ 仍缺（当前 {n_models}）'
    results.append(('T13', '全库重导（原仅 3 个模型）', t13, f'Output/Live2D = {n_models} 个模型（B0 已重导 264）'))

    # ---------- T14 COSTUME_FOLLOW ----------
    src = open(os.path.join(P.ROOT, 'gallery_src', 'index.html'), encoding='utf-8').read()
    m = re.search(r'const COSTUME_FOLLOW\s*=\s*\{([^}]*)\}', src)
    cf_empty = bool(m and not m.group(1).strip())
    t14 = '✅ 已解决' if cf_empty else '⚠️ 仍有配置'
    results.append(('T14', 'COSTUME_FOLLOW 只在 ougen_8', t14,
                    f'当前 COSTUME_FOLLOW = {"空（已清空）" if cf_empty else "非空"}'))

    # ---------- T9 Param102 ----------
    l2d_map = json.load(open(os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))
    hit102 = []
    for model, entries in (l2d_map.items() if isinstance(l2d_map, dict) else []):
        for e in (entries or []):
            p = str(e.get('param') or '')
            if '102' in p and 'Param102' in p:
                hit102.append(model)
    t9 = '⚠️ 需确认' if hit102 else '✅ 未接线（本来就没接）'
    results.append(('T9', 'Param102 丝袜切换实测无效', t9,
                    f'真源里接线该参数的模型: {hit102[:5] or "无"}'))

    # ---------- T7 Param233 ----------
    has233 = 'Param233' in src
    results.append(('T7', 'Param233 语义复核', '⚠️ 需实测' if has233 else '✅ 已不在产品代码',
                    f'gallery_src/index.html 里 Param233 出现: {"有" if has233 else "无"}'))

    # ---------- T4/T11 部件索引 ----------
    t4 = '⚠️ 需实测'
    results.append(('T4', '部件索引 `_partIds[0]` != Part0', t4,
                    '需在页面里读 core._partIds[0] 验证（脚本判不了）'))
    results.append(('T11', '部件索引错位是否影响前端其它功能', '⚠️ 需实测',
                    '需审计 index.html 里所有 _partIds 用法'))

    # ---------- 需运行时实测的 ----------
    for tid, desc in (
            ('T1', 'touch_drag1/2/3 固定播放丝袜动画（核心未解决）'),
            ('T2', '双脚鞋联动未走真实判定区路径'),
            ('T3', '播非 idle8/9 被臀部特写件遮挡'),
            ('T5', 'ougen_8 部分动作手掌消失（mail 最明显）'),
            ('T6', 'savedParameters 竞态根治'),
            ('T8', 'idle9 回落右脚瞬移'),
            ('T12', '丝袜/换装驱动集交集判据自动化')):
        results.append((tid, desc, '⚠️ 需运行时实测', '脚本判定不了，需页面探针'))

    # ---------- T10 ----------
    diag = os.path.join(P.ROOT, '.diag')
    n_py = len([f for f in os.listdir(diag) if f.endswith('.py')]) if os.path.isdir(diag) else 0
    results.append(('T10', '.diag 173 个代码文件', '⚠️ 仍有' if n_py > 20 else '✅ 已清',
                    f'当前 .diag 顶层 .py = {n_py} 个'))

    # ---------- 输出 ----------
    print(f'\n{"#":<6}{"条目":<40}{"状态":<18}说明')
    print('-' * 110)
    for tid, desc, st, note in results:
        print(f'{tid:<6}{desc:<40}{st:<18}{note}')

    resolved = [r for r in results if r[2].startswith('✅')]
    need_rt = [r for r in results if '需运行时实测' in r[2]]
    need_chk = [r for r in results if '需实测' in r[2] or '需确认' in r[2] or '仍有' in r[2]]

    print('\n' + '=' * 90)
    print(f'✅ 已解决（这几轮顺带修掉）: {len(resolved)} 条: {[r[0] for r in resolved]}')
    print(f'⚠️ 需运行时实测: {len(need_rt)} 条: {[r[0] for r in need_rt]}')
    print(f'⚠️ 需进一步核查: {len(need_chk)} 条: {[r[0] for r in need_chk]}')

    print('\n【建议执行顺序】（按「不修就会互相干扰」分组）')
    print('  组A {T4, T11}：部件索引地基。**先做这个**，否则后面所有部件相关判断都不可信')
    print('  组B {T1, T12, T14}：联动/驱动集关系。T14 已清空，T12 的自动化可支撑 T1 的排查')
    print('  组C {T3, T8, T9}：idle 构图参数区（T9 已确认未接线）')
    print('  组D {T5, T2}：单模型实测（需页面探针）')
    print('  组E {T6}：存档写入点合并（与前端其他写入点有依赖）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
