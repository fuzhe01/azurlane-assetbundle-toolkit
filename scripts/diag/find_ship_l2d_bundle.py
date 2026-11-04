#!/usr/bin/env python3
"""全盘搜索：`ship_l2d` 表是否藏在游戏的其它 AssetBundle 里。

## 为什么值得一搜

已确认 `files/AssetBundles/sharecfgdata/` 里**没有** `ship_l2d`。
但游戏有 115 个 AssetBundle 目录，表可能以 TextAsset 形式打进了别的包
（如 `artresource` / `scripts` / 某个 `*cfg*` 包）。

## 判据（不猜，直接盯特征）
`ship_l2d` 的行长这样：
```json
{"action_trigger": {...}, "action_trigger_active": {...}, "draw_able_name": "TouchDrag1",
 "ship_skin_id": 499052, "parameter": "BondEyes", "smooth": 100, ...}
```
⇒ 在**任何** TextAsset 的文本里搜 `action_trigger_active` 或 `draw_able_name`：
   - 命中 ⇒ 找到真源包，可直接解出全量（补上那 22 个模型）
   - 全盘 0 命中 ⇒ 该表确实是服务端/运行时下发，客户端资产里没有

## 成本控制
115 个目录 × 可能上千个 bundle。**先只扫名字含 cfg/data/misc/scripts 的目录**，
命中不到再放宽。每扫一个包只读 TextAsset，不碰贴图/Mesh，速度可接受。

用法:
  py -3 scripts/diag/find_ship_l2d_bundle.py --patterns action_trigger_active draw_able_name
  py -3 scripts/diag/find_ship_l2d_bundle.py --all-dirs        # 放宽到全部目录
  py -3 scripts/diag/find_ship_l2d_bundle.py --dirs sharecfgdata
"""
import os
import sys
import json
import argparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

# 优先扫这些（名字像配置/脚本/杂项）
PRIORITY_HINTS = ('cfg', 'data', 'misc', 'script', 'share', 'common', 'setting', 'resource')


def iter_bundles(root, dirs=None, all_dirs=False):
    """产出 (目录名, bundle 路径)。"""
    ab = os.path.join(root, 'files', 'AssetBundles')
    if not os.path.isdir(ab):
        raise SystemExit(f'✗ {ab} 不存在')
    names = sorted(os.listdir(ab))
    if dirs:
        names = [n for n in names if any(d in n for d in dirs)]
    elif not all_dirs:
        names = [n for n in names if any(h in n.lower() for h in PRIORITY_HINTS)]
    for d in names:
        p = os.path.join(ab, d)
        if not os.path.isdir(p):
            continue
        for fn in sorted(os.listdir(p)):
            fp = os.path.join(p, fn)
            if os.path.isfile(fp):
                yield d, fp


def scan_bundle(fp, needles):
    """返回 [(textasset 名, 命中的 needle)]。"""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    try:
        env = UnityPy.load(fp)
    except Exception:
        return []
    hits = []
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        try:
            d = o.read()
            raw = getattr(d, 'm_Script', b'') or b''
        except Exception:
            continue
        if isinstance(raw, str):
            raw = raw.encode('utf-8', 'replace')
        for nd in needles:
            if nd.encode() in raw:
                hits.append((getattr(d, 'm_Name', '') or '', nd, len(raw)))
                break
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--patterns', nargs='+',
                    default=['action_trigger_active', 'draw_able_name'])
    ap.add_argument('--dirs', nargs='+', default=None)
    ap.add_argument('--all-dirs', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()

    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    print(f'资产根 = {root}')
    print(f'搜索模式 = {a.patterns}')
    if not a.all_dirs and not a.dirs:
        print(f'（先只扫名字含 {PRIORITY_HINTS} 的目录；用 --all-dirs 放宽）')

    found = []
    n = 0
    for d, fp in iter_bundles(root, a.dirs, a.all_dirs):
        n += 1
        if a.limit and n > a.limit:
            break
        hits = scan_bundle(fp, a.patterns)
        if hits:
            print(f'  ★ {d}/{os.path.basename(fp)}')
            for name, nd, sz in hits[:5]:
                print(f'      TextAsset="{name}" 命中 "{nd}" 大小 {sz} B')
            found.append((d, os.path.basename(fp), hits))
        if n % 100 == 0:
            print(f'  [{n}] 已扫…命中 {len(found)}')

    print(f'\n=== 结果 ===')
    print(f'  扫描 bundle 数: {n}')
    print(f'  命中: {len(found)}')
    if not found:
        print('  ⇒ 全盘 0 命中 ⇒ `ship_l2d` 表**不在客户端资产里**')
        print('     （最可能是服务端下发或运行时由 il2cpp 代码拼装）')
        print('     ⇒ 补齐 22 个缺口只能靠社区快照更新，或 il2cpp 逆向')
    else:
        print('  ⇒ ★ 找到真源包！可直接解出全量，补上 22 个缺口')
    return 0


if __name__ == '__main__':
    sys.exit(main())
