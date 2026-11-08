#!/usr/bin/env python3
"""S773 第 15 步决定性实验的前置：核实「曲线是否真的驱动 ButtHeart1」。

## 为什么必须先做这一步（审核的反事实检验）
```
审核的主张：
  touch_idle24 对 ButtHeart1 是 **anim**，其曲线 Segments=[0,12,1,1.333,8,2.667,4,4,0]
  Duration=4.0 秒 ⇒ **曲线自己就是 12→0**
  ⇒ 按三分门规则（anim ⇒ pin 让路 ⇒ 曲线主导）
  ⇒ 即使 change 不生效，值也该在 4 秒内降到 0
  ⇒ 而我实测 129 次恒 12 ⇒ **层 B（曲线压不住 pin）**

反事实检验：
  若 change 修好，值会不会还是 12？审核答"不会，因为曲线会降到 0"
  ⇒ 因此 KNOWN_UNIMPLEMENTED 掩盖了层 B

## 但我上一轮实测发现一个矛盾（必须澄清）
```
Output/Live2D/ougen_8/motion/touch_idle24.motion3.json 的 Curves：
  Target='Parameter'  Id='Param280' / 'Param282' / ... （**匿名 ID**）
  ⇒ 里面**没有** Id='ButtHeart1' 的曲线
⇒ 所以"touch_idle24 有 ButtHeart1 曲线"这句话要看**映射**：
  · 若 moc3 的 ButtHeart1 对应某个 ParamNNN ⇒ 需要按索引/映射核对
  · 若确实没有 ⇒ 审核用错了数据源（可能看的是 motion_curve_sets.json 的语义层）
```

## 本脚本只做核实（不改任何东西）
```
① curve_nature.models['ougen_8'] 里三组的 ButtHeart1 语义（anim/const/none）
② moc3_params.json 里 ButtHeart1 是否真名/匿名
③ motion_curve_sets.json 里 touch_idle24 对 ButtHeart1 的段（若存在）
④ touch_idle24.motion3.json 里是否有对应曲线（按 ①②③ 的映射核对）
⇒ 输出一张对照表，决定要不要做 rAF 实验、或实验该测什么
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
OUT = os.path.join(ROOT, 'Output', 'gallery_v2')
MODEL = 'ougen_8'
PARAM = 'ButtHeart1'


def load(name):
    p = os.path.join(OUT, name)
    if not os.path.isfile(p):
        return None, p
    try:
        return json.load(open(p, encoding='utf-8')), p
    except Exception as e:
        return {'__err__': str(e)}, p


def main():
    print('=' * 96)
    print('S773 核实：曲线是否真的驱动 %s（%s）' % (PARAM, MODEL))
    print('=' * 96)

    # ① curve_nature
    cn, cnp = load('curve_nature.json')
    print('\n【① curve_nature.json】%s' % ('OK' if cn and '__err__' not in cn else 'FAIL'))
    if cn and '__err__' in cn:
        print('   读取错误:', cn['__err__'])
    mods = (cn or {}).get('models') or {}
    ou = mods.get(MODEL) or {}
    print('   models 键数 %d；%s 的组数 %s'
          % (len(mods), MODEL, len(ou) if isinstance(ou, dict) else type(ou).__name__))
    if isinstance(ou, dict) and ou:
        sample_key = list(ou.keys())[0]
        print('   组键样例: %s' % list(ou.keys())[:5])
        print('   值样例  : %s' % json.dumps(ou.get(sample_key), ensure_ascii=False)[:200])
        for grp in ('touch_idle11', 'touch_idle24', 'idle'):
            g = ou.get(grp)
            if isinstance(g, dict):
                hit = {k: v for k, v in g.items() if PARAM.lower() in str(k).lower()}
                print('   %-14s 该组键数 %-4d  %s 命中: %s'
                      % (grp, len(g), PARAM, json.dumps(hit, ensure_ascii=False)[:160]
                         if hit else '**无**'))
            else:
                print('   %-14s = %s' % (grp, type(g).__name__))

    # ② moc3_params
    mp, mpp = load('moc3_params.json')
    print('\n【② moc3_params.json】')
    if mp:
        lst = mp if isinstance(mp, list) else (mp.get(MODEL) or mp.get('models') or [])
        names = []
        if isinstance(lst, list):
            names = [str(x) if not isinstance(x, dict) else str(x.get('id') or x.get('Id') or x.get('name') or '')
                     for x in lst]
        elif isinstance(lst, dict):
            names = [str(k) for k in lst.keys()]
        print('   条目数 %d' % len(names))
        hit = [n for n in names if PARAM.lower() in n.lower()]
        print('   %s 命中: %s' % (PARAM, hit or '**无（说明是匿名 ParamNNN）**'))
        print('   名字样例: %s' % names[:8])

    # ③ motion_curve_sets
    mcs, mcsp = load('motion_curve_sets.json')
    print('\n【③ motion_curve_sets.json】')
    if mcs and '__err__' not in mcs:
        node = mcs.get(MODEL) if isinstance(mcs, dict) else None
        if node is None and isinstance(mcs, dict):
            node = mcs
        print('   顶层键数 %d；%s 节点类型 %s'
              % (len(mcs) if isinstance(mcs, dict) else 0, MODEL, type(node).__name__))
        if isinstance(node, dict):
            print('   组键样例: %s' % list(node.keys())[:6])
            for grp in ('touch_idle24', 'touch_idle11'):
                g = node.get(grp)
                if g is None:
                    print('   %-14s = **无**' % grp)
                    continue
                txt = json.dumps(g, ensure_ascii=False)
                found = PARAM.lower() in txt.lower()
                print('   %-14s 类型 %-6s 含 %s: %s'
                      % (grp, type(g).__name__, PARAM, found))
                if found and isinstance(g, dict):
                    for k, v in g.items():
                        if PARAM.lower() in str(k).lower():
                            print('        %s -> %s'
                                  % (k, json.dumps(v, ensure_ascii=False)[:220]))
                elif found and isinstance(g, list):
                    for it in g:
                        if PARAM.lower() in json.dumps(it, ensure_ascii=False).lower():
                            print('        %s' % json.dumps(it, ensure_ascii=False)[:220])
    else:
        print('   读取失败:', (mcs or {}).get('__err__'))

    # ④ motion3 曲线
    print('\n【④ motion3.json 曲线】')
    for grp in ('touch_idle24', 'touch_idle11'):
        p = os.path.join(ROOT, 'Output', 'Live2D', MODEL, 'motion',
                         '%s.motion3.json' % grp)
        if not os.path.isfile(p):
            print('   %-14s 文件不存在: %s' % (grp, p))
            continue
        d = json.load(open(p, encoding='utf-8'))
        cs = d.get('Curves') or []
        ids = [str(c.get('Id')) for c in cs]
        print('   %-14s Duration=%-5s Curves=%-4d 真名命中=%s'
              % (grp, d.get('Meta', {}).get('Duration'), len(cs),
                 [i for i in ids if PARAM.lower() in i.lower()] or '无'))
        # 找 ParamNNN 里是否有段长 9（审核给的 Segments 长度）
        for c in cs:
            seg = c.get('Segments') or []
            if len(seg) == 9 and seg[:2] == [0, 12]:
                print('        ★ 段形如 [0,12,...] 的曲线: Id=%s Segments=%s'
                      % (c.get('Id'), seg))

    print('\n' + '=' * 96)
    print('⇒ 结论取决于上面 ②③④ 的映射：')
    print('   · 若 motion_curve_sets 里 touch_idle24 含 ButtHeart1 ⇒ 曲线**语义上**驱动它')
    print('     但 motion3 里是匿名 Id ⇒ 需要 moc3 ID↔名字映射才能核对具体段')
    print('   · 若三者都查不到 ButtHeart1 ⇒ 审核的"曲线 12→0"用错了数据源')
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())