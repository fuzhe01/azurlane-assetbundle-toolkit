#!/usr/bin/env python3
"""C4 真源直读：从源包里读 `MeshRenderer.enabled`（官方 `Raycast()` 唯一的跳过判据）。

## 为什么这条是决定性的一步

从 `global-metadata.dat` 反查得到的**官方 `CubismRaycaster.Raycast()`** 源码级逻辑
（方法名 `RaycastDrawable / RayIntersectMesh / RayIntersectTriangle / LineExtentBoxIntersection`
全在 `CubismRaycaster` 类里，见 `md_owner_of_method.py`）：

    for (var i = 0; i < Raycastables.Length; i++) {
        if (!raycastable.MeshRenderer.enabled) { continue; }   // ★ 唯一的跳过判据
        ...
    }

**注意：不是 `getDrawableDynamicFlagIsVisible`，是 `MeshRenderer.enabled`。**
两者是**两个不同层**：

| 层 | 判据 | 谁设置 | 我们之前测过吗 |
|---|---|---|---|
| Cubism core | `getDrawableDynamicFlagIsVisible` | 由部件不透明度算出 | ✅ 测过：Touch* 静止态 false |
| Unity 引擎 | `MeshRenderer.enabled` | **游戏代码显式设置** | ❌ **从未测过** |

我此前把这两层搞混了，于是得出「照搬官判据 ⇒ 44→10 全灭」的结论，
并据此把这个判据整个否证掉。**那个否证是针对错误判据的**。
`MeshRenderer.enabled` 与部件不透明度无关，所以 `Touch*` 在静止态它可以是 **true**。

## 本脚本要回答
① 源包里 `Touch*` 挂的 `MeshRenderer` 的 `m_Enabled` 是 1 还是 0？
② 如果是 1 ⇒ **它就是 C4 的正确判据**：静止态 enabled=true（可点），
   被动作移出时游戏把 enabled 置 false（不可点）。
③ 如果全 0 ⇒ 说明 Azur Lane 真的不用这条（需另找）。

## 读法
UnityPy 读 `MeshRenderer` → `m_Enabled` 是 Unity 序列化字段（不是 Cubism 的）。
`CubismRenderer._meshRenderer` 是 PPtr，指向该组件 —— 用它把 drawable 与 MeshRenderer 对上。

用法:
  py -3 scripts/diag/c4_meshrenderer_enabled.py --ship ougen_8
  py -3 scripts/diag/c4_meshrenderer_enabled.py --survey 30
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def bundle_path(root, ship):
    for c in (os.path.join(root, ship), os.path.join(root, ship + '.bundle')):
        if os.path.exists(c):
            return c
    return None


def scan(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    root = l2d_root()
    bp = bundle_path(root, ship)
    if not bp:
        return {'ship': ship, 'error': 'no bundle'}
    env = UnityPy.load(bp)

    scripts = {}
    for o in env.objects:
        if o.type.name == 'MonoScript':
            try:
                d = o.read()
                scripts[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
            except Exception:
                pass
    gb = {}
    for o in env.objects:
        if o.type.name == 'GameObject':
            try:
                gb[o.path_id] = o.read().m_Name
            except Exception:
                pass

    # ① 所有 MeshRenderer 的 enabled 状态，按宿主 GameObject 名
    mr_enabled = {}
    for o in env.objects:
        if o.type.name != 'MeshRenderer':
            continue
        try:
            d = o.read()
            gname = gb.get(d.m_GameObject.path_id, '')
            mr_enabled[gname] = getattr(d, 'm_Enabled', None)
        except Exception:
            pass

    # ② CubismRenderer 的 _meshRenderer PPtr → 对上 drawable 名
    links = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read()
            cname = scripts.get(d.m_Script.path_id, '')
            if cname != 'CubismRenderer':
                continue
        except Exception:
            continue
        tt = None
        try:
            tt = o.read_typetree()
        except Exception:
            pass
        go = gb.get(d.m_GameObject.path_id, '')
        mr = tt.get('_meshRenderer') if isinstance(tt, dict) else None
        mr_path = mr.get('m_PathID') if isinstance(mr, dict) else None
        links.append({'drawable': go, 'meshRenderer_path': mr_path})

    # ③ Raycastable 的宿主（哪些 drawable 注册为判定区）
    ray_hosts = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read()
            if scripts.get(d.m_Script.path_id) != 'CubismRaycastable':
                continue
        except Exception:
            continue
        ray_hosts.append(gb.get(d.m_GameObject.path_id, ''))

    return {
        'ship': ship,
        'mr_enabled': mr_enabled,
        'links': links,
        'ray_hosts': ray_hosts,
    }


def show(r):
    if r.get('error'):
        print(f'  ✗ {r["ship"]}: {r["error"]}')
        return
    print(f'\n=== {r["ship"]} ===')
    print(f'  MeshRenderer 组件 {len(r["mr_enabled"])} 个，'
          f'CubismRenderer {len(r["links"])} 个，Raycastable {len(r["ray_hosts"])} 个')
    # MeshRenderer enabled 分布
    c = collections.Counter(r['mr_enabled'].values())
    print(f'  MeshRenderer.m_Enabled 分布: {dict(c)}')

    # 关键：Raycastable 宿主（判定区）的 MeshRenderer 状态
    ray = set(r['ray_hosts'])
    print(f'\n  ★ 判定区（Raycastable 宿主）的 MeshRenderer.enabled:')
    cc = collections.Counter()
    detail = []
    for h in r['ray_hosts']:
        v = r['mr_enabled'].get(h, 'NO_MESHRENDERER')
        cc[v] += 1
        detail.append((h, v))
    print(f'    分布 = {dict(cc)}')
    for h, v in detail[:15]:
        print(f'    {h:<20} m_Enabled={v}')

    # 对照：非判定区的 Touch* 标记
    touch_all = [g for g in r['mr_enabled'] if g.startswith('Touch')]
    non_ray = [g for g in touch_all if g not in ray]
    print(f'\n  对照：Touch* 但**不是** Raycastable 宿主的 {len(non_ray)} 个')
    for g in non_ray[:10]:
        print(f'    {g:<20} m_Enabled={r["mr_enabled"].get(g)}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', action='append', default=None)
    ap.add_argument('--survey', type=int, default=0)
    a = ap.parse_args()

    if a.survey:
        root = l2d_root()
        ships = sorted(os.listdir(root))[:a.survey]
        agg = collections.Counter()
        ray_enabled = collections.Counter()
        for s in ships:
            r = scan(s)
            if r.get('error'):
                continue
            ray = set(r['ray_hosts'])
            for h in ray:
                v = r['mr_enabled'].get(h, 'NO_MR')
                ray_enabled[v] += 1
            agg['ships'] += 1
            agg['raycastable'] += len(ray)
        print(f'抽查 {agg["ships"]} 个模型，判定区 MeshRenderer.enabled 分布:')
        for k, v in ray_enabled.most_common():
            print(f'   {k}: {v}')
        return 0

    ships = a.ship or ['ougen_8', 'aersasi_3', 'yilishabai_6']
    for s in ships:
        show(scan(s))
    return 0


if __name__ == '__main__':
    sys.exit(main())
