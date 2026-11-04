#!/usr/bin/env python3
"""诊断 `ailunsamuna_3` 缺 look 参数 —— 按用户判据「单模型问题 = 真源端没落实」。

## 用户的核心判据（2026-11-04 提出，本脚本的依据）

> 「以后出现什么问题，应该先看看游戏里有没有类似的问题，
>   如果游戏里没有问题的话**一定是真源端数据不全或者没有全部落实**。
>   单独一个模型的问题**一定是真源端出问题了**。」

## 事实
```
l2d_runtime_meta.json: 264 个模型，只有 ailunsamuna_3 的 look = []
闸门 M01.a 唯一 FAIL 项 = ailunsamuna_3
```
⇒ 按判据，**不是这个模型特殊**，而是提取链在某一步把它丢了。

## 要查的三层（逐层排除）
1. **源包层**：`live2d/ailunsamuna_3` 里到底有没有 `CubismLookParameter` 组件？
   - 有 ⇒ **提取脚本漏了**（真源端 bug）
   - 没有 ⇒ 换一种可能：这个模型的跟随是由别的类实现（如 `CubismLookController` 的
     参数不同），或该模型确实无跟随（游戏里也无）⇒ **游戏没问题就说明是我们漏了**
2. **组件字段层**：若有，dump 全部字段，与标准形态（ParamAngleX/Y=30 等）对比
3. **对照层**：取 2 个正常模型（ougen_8 / aersasi_3）做阳性对照，
   确认提取脚本在它们身上能读到 —— 证明脚本本身没坏

用法:
  py -3 scripts/diag/m01_ailunsamuna_look_cause.py
"""
import os
import sys
import json
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

TARGET = 'ailunsamuna_3'
CONTROLS = ['ougen_8', 'aersasi_3', 'yilishabai_6']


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
    """扫源包里所有 Cubism* 组件，重点 CubismLookParameter / CubismLookController。"""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    root = l2d_root()
    bp = bundle_path(root, ship)
    if not bp:
        return {'ship': ship, 'error': 'bundle 不存在: ' + str(bp)}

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

    cnt = collections.Counter()
    look_params = []
    look_ctl = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read()
            cname = scripts.get(d.m_Script.path_id, '')
        except Exception:
            continue
        cnt[cname] += 1
        if cname not in ('CubismLookParameter', 'CubismLookController'):
            continue
        gname = ''
        try:
            gname = gb.get(d.m_GameObject.path_id, '')
        except Exception:
            pass
        tt = {}
        try:
            tt = o.read_typetree()
        except Exception as e:
            tt = {'_err': repr(e)}
        rec = {'go': gname, 'tt': tt}
        if cname == 'CubismLookParameter':
            look_params.append(rec)
        else:
            look_ctl.append(rec)

    return {
        'ship': ship,
        'bundle': os.path.relpath(bp, root),
        'mono_total': sum(cnt.values()),
        'mono_cnt': dict(cnt),
        'look_params': look_params,
        'look_ctl': look_ctl,
    }


def show(r):
    if r.get('error'):
        print(f'  ✗ {r["ship"]}: {r["error"]}')
        return
    lp = r.get('look_params') or []
    lc = r.get('look_ctl') or []
    print(f'\n=== {r["ship"]} ===  MonoBehaviour 共 {r["mono_total"]}')
    print(f'  CubismLookParameter  = {len(lp)}')
    print(f'  CubismLookController = {len(lc)}')
    for rec in lp:
        print(f'    Param GO="{rec["go"]}"  fields={json.dumps(rec["tt"], ensure_ascii=False, default=str)[:260]}')
    for rec in lc:
        print(f'    Controller GO="{rec["go"]}"  fields={json.dumps(rec["tt"], ensure_ascii=False, default=str)[:260]}')


def main():
    print('=' * 74)
    print('按用户判据：单模型问题 ⇒ 一定是真源端没落实')
    print(f'目标 = {TARGET}')
    print('=' * 74)

    rt = scan(TARGET)
    show(rt)

    # 关键判据
    n_lp = len(rt.get('look_params') or [])
    print('\n' + '-' * 74)
    if n_lp > 0:
        print(f'⇒ ★ 源包里**有** {n_lp} 个 CubismLookParameter，但产物是空')
        print('   ⇒ 结论：**提取脚本漏了**（真源端 bug，不是模型特殊）')
        print('   ⇒ 下一步：查 extract_l2d_runtime_meta.py 为何对这个模型返回空')
    else:
        print('⇒ 源包里**没有** CubismLookParameter')
        print('   ⇒ 需确认：游戏里这个模型是否真的不跟随？')
        print('     若游戏里跟随正常 ⇒ 说明跟随是由其它机制实现，我们找错了类')
        print('     （候选：CubismLookController 的参数来自 model3.json 的 Groups，')
        print('       但我们没有 model3 ⇒ 见 SOURCE_OF_TRUTH.md D-1）')

    print('\n' + '=' * 74)
    print('【阳性对照】正常模型应当能读到 look 参数')
    for c in CONTROLS:
        rc = scan(c)
        if rc.get('error'):
            print(f'  {c}: {rc["error"]}')
            continue
        n = len(rc.get('look_params') or [])
        flag = '✅' if n else '❌'
        print(f'  {c:<16} CubismLookParameter = {n}  {flag}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
