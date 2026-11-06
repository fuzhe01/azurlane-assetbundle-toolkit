#!/usr/bin/env python3
"""从 global-metadata.dat 提取「游戏脚本源路径」与「Live2D 相关类/方法」。

## 为什么这一步值
```
⓪ 仪器自测已通过（Live2dChar / SetParameterValue / GetTouchPart / FinishAction 全在）
⇒ 符号表可用

本轮要回答三件事：
① 游戏有哪些 .cs 脚本（源路径会留在字符串池里）⇒ 知道第 2 层的边界
② Live2dChar / CubismModel 有哪些方法（C# 侧）⇒ 对照我们已实现的
③ 哪些参数名是「只在 C# 里出现、配置表里没有」的 ⇒ **一只鞋这类问题的完整清单**
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
OUTDIR = os.path.join(ROOT, 'docs', 'spec')


def main():
    data = open(META, 'rb').read()
    ss = [m.group().decode('ascii', 'ignore') for m in re.finditer(rb'[\x20-\x7e]{3,}', data)]
    print(f'总字符串: {len(ss)}')

    # ⓪ 仪器自测
    blob = '\n'.join(ss)
    anchors = ['Live2dChar', 'SetParameterValue', 'GetTouchPart', 'FinishAction']
    print('\n【⓪ 仪器自测】')
    ok_all = True
    for a in anchors:
        ok = a in blob
        ok_all = ok_all and ok
        print(f'  {"OK" if ok else "MISS"} {a}')
    if not ok_all:
        print('  仪器不可用，退出')
        return 3
    print('  全部命中 ⇒ 可用')

    # ① 源路径
    print('\n【① Assets 脚本源路径】')
    paths = set()
    for s in ss:
        t = s.strip('"').strip('$').strip('%').strip('&').strip('#').strip('!').strip('(')
        if re.search(r'Assets[\\/]Scripts', t) and (t.endswith('.cs') or '.cs' in t):
            paths.add(t)
    paths = sorted(paths)
    print(f'  共 {len(paths)} 条')
    for p in paths[:40]:
        print(f'   {p}')

    # ② Live2D 类名（带 | 的是「命名空间|类」格式）
    print('\n【② Live2D 相关类名】')
    cls = set()
    for s in ss:
        t = s.strip('"').strip('$').strip('%').strip('&').strip('#').strip('!')
        if re.search(r'(Live2d|Live2D)', t) and '|' in t:
            cls.add(t)
    cls = sorted(cls)
    print(f'  共 {len(cls)} 条')
    for c in cls[:60]:
        print(f'   {c}')

    # ③ 方法名候选：驼峰式、含 Param / Touch / Motion / Shoe
    print('\n【③ 方法/字段名候选（C# 侧，含关键词）】')
    meth = set()
    for s in ss:
        t = s.strip()
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{3,48}', t):
            continue
        if re.search(r'(Param|Touch|Motion|Shoe|Stock|Cloth|Idle|Drag|Action)', t):
            meth.add(t)
    meth = sorted(meth)
    print(f'  共 {len(meth)} 条')
    for m in meth[:80]:
        print(f'   {m}')

    # ④ 与配置表对照：哪些参数名只在 C# 里出现
    cfg = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
    cfg_params = {str(r.get('parameter')) for r in cfg.values()
                  if isinstance(r, dict) and r.get('parameter')}
    print(f'\n【④ 配置表里的参数名: {len(cfg_params)} 个】')

    os.makedirs(OUTDIR, exist_ok=True)
    out = os.path.join(OUTDIR, 'il2cpp_symbols.txt')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('# il2cpp 符号抽取 (global-metadata.dat)\n\n')
        f.write(f'## Assets 脚本源路径 ({len(paths)})\n')
        for p in paths:
            f.write(p + '\n')
        f.write(f'\n## Live2D 类名 ({len(cls)})\n')
        for c in cls:
            f.write(c + '\n')
        f.write(f'\n## 方法/字段名候选 ({len(meth)})\n')
        for m in meth:
            f.write(m + '\n')
    print(f'\n已写盘 {out}')

    # ⑤ 只在 C# 出现的关键词
    print('\n【⑤ 只在 C# 符号里出现、配置表里没有的「鞋/袜类」词】')
    hits = [m for m in meth if re.search(r'(Shoe|Stock|Sock|Cloth)', m)]
    for m in hits:
        in_cfg = m in cfg_params
        print(f'  {m}  {"（配置表里也有）" if in_cfg else "**只在 C# 里**"}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
