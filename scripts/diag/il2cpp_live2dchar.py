#!/usr/bin/env python3
"""提取 `Live2dChar.cs` 周边的符号面 + 鞋袜类符号（判「只在 C# 里控制」的清单）。

## 为什么
```
① 源路径里找到 `\\Assets\\Scripts\\Core\\ObBase\\Live2dChar.cs`
   ⇒ 这是第 1 层（Unity 组件）的入口，第 2 层（C# 逻辑）也在附近
② 若能从符号里拿到 Live2dChar 的方法列表 ⇒ 能对照我们已实现的，找出缺口
③ 若「鞋袜类」参数名只在 C# 符号里出现、配置表里没有
   ⇒ 那就是「一只鞋」这类问题的完整清单
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')


def clean(s):
    """去掉 il2cpp 字符串池里的 length-prefix 噪声字符。"""
    return s.strip(' \t\r\n"\'$%&#!)(*+-[]{}<>|~`^@:;,.\\/')


def main():
    data = open(META, 'rb').read()
    ss = [m.group().decode('ascii', 'ignore') for m in re.finditer(rb'[\x20-\x7e]{3,}', data)]
    blob = '\n'.join(ss)

    # ⓪ 自测
    for a in ('Live2dChar', 'SetParameterValue', 'GetTouchPart', 'FinishAction'):
        if a not in blob:
            print(f'❌ 仪器不可用（缺 {a}）')
            return 3
    print('⓪ 仪器自测通过')

    # ① Live2d / ObBase / Cubism 源路径
    print('\n【① Live2d / ObBase / Cubism 源路径】')
    paths = set()
    for s in ss:
        t = clean(s)
        if re.search(r'Live2d|ObBase|Cubism', t, re.I) and '.cs' in t:
            paths.add(t)
    for p in sorted(paths):
        print('  ' + p)
    print(f'  共 {len(paths)} 条')

    # ② 鞋袜类符号
    print('\n【② 含 Shoe / Stock / Sock / Cloth 的符号】')
    shoe = set()
    for s in ss:
        t = clean(s)
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{2,48}', t) and re.search(r'(Shoe|Stock|Sock|Cloth)', t):
            shoe.add(t)
    cfg = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
    cfg_params = {str(r.get('parameter')) for r in cfg.values()
                  if isinstance(r, dict) and r.get('parameter')}
    for x in sorted(shoe):
        tag = '配置表里也有' if x in cfg_params else '**只在 C# 符号里**'
        print(f'  {x:<30} {tag}')
    print(f'  共 {len(shoe)} 条')

    # ③ Live2dChar 的方法名候选（跟 Live2d 同段落、驼峰式）
    print('\n【③ 疑似 Live2dChar 的方法名（驼峰 + 与 Live2D 语义相关）】')
    cand = set()
    for s in ss:
        t = clean(s)
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{3,40}', t):
            continue
        if re.search(r'^[A-Z]', t) and re.search(
                r'(Param|Touch|Motion|Action|Idle|Live2d|Cubism|Drag|Audio|Voice|Part)', t):
            cand.add(t)
    for c in sorted(cand)[:120]:
        print('  ' + c)
    print(f'  共 {len(cand)} 条（已截断显示 120）')

    # ④ 关键判断：有没有「参数名常量」类的符号
    print('\n【④ 是否是「参数名字符串常量」（Param 开头 + 数字/驼峰）】')
    pconst = sorted({clean(s) for s in ss
                     if re.fullmatch(r'Param(?:[A-Z][A-Za-z0-9_]*|\d+)', clean(s))})
    print(f'  共 {len(pconst)} 个 Param* 符号')
    for p in pconst[:60]:
        print('  ' + p)

    return 0


if __name__ == '__main__':
    sys.exit(main())
