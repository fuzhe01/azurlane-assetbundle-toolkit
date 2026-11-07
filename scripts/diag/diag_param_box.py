#!/usr/bin/env python3
"""S498 定位 mingji_2/ParamBox 为何回落到 0（initN=1 说明初始化跑过了）。

## 现象（WF-16 第19步实测）
```
mingji_2 / ParamBox  期望=1  实测=**0**  initN=1  initModel='mingji_2'
⇒ 初始化确实执行了（initN=1 且 initModel 匹配）
⇒ 但参数最终是 0 ⇒ **被某个更高优先级的东西覆盖了**
```

## 已排除
```
curve_nature : 23 个组全是 **const**（不是 anim 让路）
state_sets   : **不管它**（不在 actionStatePins 里）
```

## 待查
```
① ParamBox 的 moc3 默认值是多少？（若默认=0，则"回到默认"很自然）
② ParamBox 是否被 physics 覆盖？（§332 有 physics 白名单复写）
③ ParamBox 是否被 `beforeModelUpdate` 的 pin 层写？
④ 是否 P_BASE(10) 太低，被某个 P_ 更高的层压住？
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
G = os.path.join(ROOT, 'Output', 'gallery_v2')


def main():
    print('=' * 78)
    print('S498 mingji_2 / ParamBox 回落 0 的追溯')
    print('=' * 78)

    # ① 真源行
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        if str(v.get('parameter') or '') == 'ParamBox':
            print('\n[①] 真源 id=%s' % k)
            for kk in ('draw_able_name', 'parameter', 'mode', 'start_value',
                       'revert', 'smooth', 'range', 'action_trigger'):
                if kk in v:
                    print('     %-16s = %s' % (kk, json.dumps(v[kk], ensure_ascii=False)))

    # ② 是否在 costume 表（会被装扮热区管）
    cp = json.load(open(os.path.join(G, 'costume_params.json'), encoding='utf-8'))
    rows = cp.get('mingji_2') or []
    hit = [r for r in rows if str(r.get('id')) == 'ParamBox']
    print('\n[②] costume_params.json 里有它吗: %s' % (json.dumps(hit, ensure_ascii=False) if hit else '**无**'))

    # ③ param_drawables（physics / 驱动件）
    mp = os.path.join(ROOT, '.diag', 'param_drawables', 'map.json')
    if os.path.isfile(mp):
        m = json.load(open(mp, encoding='utf-8'))
        _mb = m.get('ParamBox')
        print('[③] param_drawables[ParamBox]: %s'
              % (json.dumps(_mb, ensure_ascii=False)[:160] if _mb else '无'))

    # ④ 是否出现在 moc3
    moc = json.load(open(os.path.join(G, 'moc3_params.json'), encoding='utf-8'))
    print('[④] 在 moc3 里: %s' % ('ParamBox' in (moc.get('mingji_2') or [])))

    print('')
    print('=' * 78)
    print('⇒ 下一步：若 start_value=1 而实测 0，且不在 costume/pins 里，')
    print('   则最可能是 **P_BASE(10) 太低** 被曲线层或 physics 压住')
    print('   ⇒ 需在运行时读「写后立刻读」与「下一帧读」的对比')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())