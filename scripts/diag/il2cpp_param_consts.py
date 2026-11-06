#!/usr/bin/env python3
"""从 il2cpp 符号表找出「真鞋袜类」与「Param* 常量」—— 判「只在 C# 里控制」的清单。

## 上一版的噪声
```
关键词含 `Sock` ⇒ 匹配到 Socket/Baselib_Socket_* 全部网络符号（几十条噪声）
⇒ 必须排除 'ocke'（socket 的特征）
```

## 本版判据
```
真鞋袜类 = 匹配 (Shoe|Stock|Cloth|Wear|Dress) 且**不含** 'ocke'
Param 常量 = 严格 ^Param([A-Z]...|\d+)$
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')

STRIP = ' \t\r\n"\'$%&#!)(*+-[]{}<>|~`^@:;,.\\/'


def clean(s):
    return s.strip(STRIP)


def main():
    data = open(META, 'rb').read()
    ss = [m.group().decode('ascii', 'ignore') for m in re.finditer(rb'[\x20-\x7e]{3,}', data)]
    blob = '\n'.join(ss)
    for a in ('Live2dChar', 'CubismParameterStore', 'SetParameterValue'):
        if a not in blob:
            print(f'❌ 仪器不可用（缺 {a}）')
            return 3
    print('⓪ 仪器自测通过（含 CubismParameterStore —— **游戏自己就用官方快照组件**）')

    cfg = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
    cfg_params = {str(r.get('parameter')) for r in cfg.values()
                  if isinstance(r, dict) and r.get('parameter')}

    print('\n【① 真鞋袜类符号（已排除 socket 噪声）】')
    u = set()
    for s in ss:
        t = clean(s)
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{2,48}', t):
            continue
        if re.search(r'(Shoe|Stock|Cloth|Wear|Dress)', t, re.I) and 'ocke' not in t.lower():
            u.add(t)
    for x in sorted(u):
        tag = '（配置表里也有）' if x in cfg_params else '**只在 C# 符号里**'
        print(f'  {x:<34}{tag}')
    print(f'  共 {len(u)} 条')

    print('\n【② Param* 常量（可能是参数名硬编码）】')
    p = sorted({clean(s) for s in ss if re.fullmatch(r'Param(?:[A-Z][A-Za-z0-9_]*|\d+)', clean(s))})
    print(f'  共 {len(p)} 个')
    for x in p[:60]:
        tag = '（配置表里也有）' if x in cfg_params else '**只在 C# 里**'
        print(f'  {x:<34}{tag}')

    print('\n【③ 结论：只在 C# 里出现的参数名清单】')
    only_c = sorted({x for x in p if x not in cfg_params})
    print(f'  {len(only_c)} 个：')
    for x in only_c[:80]:
        print('  ' + x)

    return 0


if __name__ == '__main__':
    sys.exit(main())
