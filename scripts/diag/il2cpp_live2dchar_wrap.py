#!/usr/bin/env python3
"""提取 `Live2dCharWrap` 暴露的**完整方法/属性清单**（第 2 层的正式边界）。

## 为什么这是关键
```
Live2dCharWrap 是 ToLua 生成的包装类 ⇒ 它列出的每个方法就是「lua 能调的 C# 接口」
⇒ 这就是游戏第 2 层的**全部可见面**
⇒ 对照我们已实现的，缺口一目了然（不靠关键词猜）
```

## 提取方法
```
① 定位 Live2dCharWrap 在字符串池里的**注册块**（ToLua 的注册项是连续排列的）
② 从该块里抽取「方法名 / get_Xxx / set_Xxx」三类
③ 分类：参数类 / 触摸类 / 动作类 / 反应类 / 拖拽类 / 快照类 / 其它
④ 对照 index.html 的 __l2* 出口 + 产品函数名
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
OUT = os.path.join(ROOT, 'docs', 'spec', 'live2dchar_wrap.md')

STRIP = ' \t\r\n"\'$%&#!)(*+-[]{}<>|~`^@:;,.\\/'


def clean(s):
    return s.strip(STRIP)


def main():
    data = open(META, 'rb').read()
    ss = [m.group().decode('ascii', 'ignore') for m in re.finditer(rb'[\x20-\x7e]{3,}', data)]
    blob = '\n'.join(ss)

    for a in ('Live2dCharWrap', 'SetParameterValue', 'RefreshParameterStore', 'SetTouchParts'):
        if a not in blob:
            print(f'❌ 仪器不可用（缺 {a}）')
            return 3
    print('⓪ 仪器自测通过')

    # ① 找 Live2dCharWrap 的注册区位
    idx = [i for i, s in enumerate(ss) if 'Live2dCharWrap' in s]
    print(f'\nLive2dCharWrap 出现在 {len(idx)} 处: {idx[:12]}')

    # ② 收集候选成员：ToLua 会为每个成员生成一个独立字符串
    #    判据：驼峰式标识符 + 不以 Wrap/Core/Framework 结尾 + 长度 3~40
    cand = set()
    for i in idx:
        lo, hi = max(0, i - 400), min(len(ss), i + 400)
        for s in ss[lo:hi]:
            t = clean(s)
            if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{2,40}', t):
                continue
            if t.endswith('Wrap') or t.endswith('Core') or t.endswith('Framework'):
                continue
            cand.add(t)

    print(f'\n提取候选成员 {len(cand)} 个')

    # ③ 分类
    groups = {
        '参数写入/模式（最关键）': re.compile(
            r'^(SetParameterValue|AddParameterValue|ChangeParameterData|SetParaRange|'
            r'get_Additive|get_BlendAdditive|get_BlendMultiply|GetParameter|get_DefaultValue|'
            r'get_MaximumValue|get_MinimumValue|get_Value|set_Value)', re.I),
        '官方快照（CubismParameterStore）': re.compile(r'ParameterStore', re.I),
        '触摸/部位': re.compile(r'(TouchPart|TouchParts|DragPart|DragParts|DrawablePart|CenterPart)', re.I),
        '动作/播放': re.compile(r'(SetAction|Action2Id|FinishAction|SetReactMotions|PlayAction|StopAction|IsPlaying)', re.I),
        '反应/视线': re.compile(r'(React|Igonre|Ignore|Focus|Aim|Look|Gyro|Fix)', re.I),
        '拖拽/输入': re.compile(r'(MouseInput|DragCheck|Rate|Delta|Mouse)', re.I),
    }
    print('\n【分类结果】')
    res = {}
    for name, rx in groups.items():
        hits = sorted(m for m in cand if rx.search(m))
        res[name] = hits
        print(f'\n  【{name}】{len(hits)} 条')
        for h in hits[:40]:
            print('    ' + h)

    # ④ 对照我们的实现
    html = open(os.path.join(ROOT, 'gallery_src', 'index.html'), encoding='utf-8').read()
    ours = set(re.findall(r'window\.(__l2[A-Za-z0-9_]*)', html))

    print('\n【关键缺口：C# 有、我们完全没有的】')
    gaps = []
    for name in ('参数写入/模式（最关键）', '官方快照（CubismParameterStore）'):
        for m in res.get(name, []):
            core = re.sub(r'^(get_|set_|Set|Get|Add|Change)', '', m)
            found = False
            for o in ours:
                if core.lower() in o.lower():
                    found = True
                    break
            if re.search(r'function\s+' + re.escape(core) + r'\b', html):
                found = True
            if not found:
                gaps.append(m)
    for g in gaps:
        print('  ✗ ' + g)

    # ⑤ 写盘
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('# Live2dCharWrap 暴露的接口（第 2 层正式边界）\n\n')
        f.write('来源: `files/il2cpp/global-metadata.dat`（ToLua 生成的 Wrap 注册表）\n\n')
        for name, hits in res.items():
            f.write(f'## {name} ({len(hits)})\n')
            for h in hits:
                f.write(f'- {h}\n')
            f.write('\n')
        f.write('## 疑似缺口\n')
        for g in gaps:
            f.write(f'- {g}\n')
    print(f'\n已写盘 {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
