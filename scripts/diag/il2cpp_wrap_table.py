#!/usr/bin/env python3
"""挖掘 ToLua Wrap 方法表 —— 这是「lua 能调用的 C# 接口」的**正式边界**。

## 为什么用 Wrap 表而不是关键词猜
```
上一版用 (Shoe|Stock|Cloth) 猜 ⇒ 撞到 Socket / Address / Unity Cloth 物理（几十条噪声）
Wrap 表是**结构化的**：
  ToLua 生成的 Wrap 类里，每个被暴露的 C# 成员都有一个注册项
  命名格式（ToLua 惯例）：`类名|方法名` 或直接是方法名字符串
⇒ 从 Wrap 出发，拿到的就是「lua 侧真实可调的接口清单」，没有噪声
```

## 判据
```
⓪ 自测：已知 Live2dCharWrap 存在 + 必须能找到 SetParameterValue / GetTouchPart
① 找出所有 *Wrap 类名（`XxxWrap`）
② 从 Live2dCharWrap 区段提取它暴露的方法/属性名
③ 对照我们已实现的（__l2* 出口 + 产品函数），列出真缺口
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
OUT = os.path.join(ROOT, 'docs', 'spec', 'wrap_surface.txt')

STRIP = ' \t\r\n"\'$%&#!)(*+-[]{}<>|~`^@:;,.\\/'


def clean(s):
    return s.strip(STRIP)


def main():
    data = open(META, 'rb').read()
    ss = [m.group().decode('ascii', 'ignore') for m in re.finditer(rb'[\x20-\x7e]{3,}', data)]
    blob = '\n'.join(ss)

    # ⓪ 自测
    for a in ('Live2dCharWrap', 'SetParameterValue', 'GetTouchPart'):
        if a not in blob:
            print(f'❌ 仪器不可用（缺 {a}）')
            return 3
    print('⓪ 仪器自测通过')

    # ① 所有 Wrap 类名
    print('\n【① 全部 *Wrap 类名】')
    wraps = set()
    for s in ss:
        t = clean(s)
        # 形如 `|Live2dCharWrap` / `Live2dCharWrap` / `*Live2dCharWrap`
        m = re.search(r'([A-Za-z_][A-Za-z0-9_]*Wrap)', t)
        if m and len(m.group(1)) < 60:
            wraps.add(m.group(1))
    wraps = sorted(wraps)
    print(f'  共 {len(wraps)} 个')
    for w in wraps[:80]:
        print('  ' + w)

    # ② Live2dCharWrap 的注册项：ToLua 通常把「方法名」作为独立字符串常量
    #    判据：在 metadata 里，「方法名」会与 Wrap 类名**相邻出现**（注册表连续）
    #    保守做法：取所有「看起来是 C# public 成员」的驼峰标识符
    print('\n【② Live2dCharWrap 关联的成员名（保守提取）】')
    # 找 Live2dCharWrap 在 ss 里的索引，取其邻域
    idx = [i for i, s in enumerate(ss) if 'Live2dCharWrap' in s]
    print(f'  Live2dCharWrap 出现 {len(idx)} 处，位置: {idx[:10]}')
    members = set()
    for i in idx:
        # 取前后各 200 条作为「邻域」
        lo = max(0, i - 200)
        hi = min(len(ss), i + 200)
        for s in ss[lo:hi]:
            t = clean(s)
            if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{2,40}', t):
                members.add(t)
    print(f'  邻域内标识符 {len(members)} 个')

    # ③ 与 Live2D 语义相关的成员
    print('\n【③ 邻域内与 Live2D 语义相关的成员（这就是 lua 可调接口候选）】')
    KW = re.compile(r'(Param|Touch|Motion|Action|Idle|Live2d|Cubism|React|Voice|Audio|'
                    r'Ignore|Focus|Part|Drag|Play|Stop|Set|Get|Change)', re.I)
    rel = sorted(m for m in members if KW.search(m))
    for m in rel[:150]:
        print('  ' + m)
    print(f'  共 {len(rel)} 条')

    # ④ 对照：我们 index.html 里的 __l2* 出口
    html = open(os.path.join(ROOT, 'gallery_src', 'index.html'), encoding='utf-8').read()
    ours = set(re.findall(r'window\.(__l2[A-Za-z0-9_]*)', html))
    print(f'\n【④ 我们的探针出口 {len(ours)} 个】')

    # ⑤ 把 Wrap 成员按「我们有没有对应实现」分成两栏（启发式：
    #    成员名去掉 Set/Get 后，与 ours 里某个名字有交集即视为「有」）
    print('\n【⑤ Wrap 成员 vs 我们的实现（启发式对照）】')
    def has_ours(m):
        core = re.sub(r'^(Set|Get|Is|Do|On)', '', m)
        for o in ours:
            if core.lower() in o.lower() or m.lower() in o.lower():
                return True
        # 也查产品函数名
        if re.search(r'function\s+' + re.escape(core), html):
            return True
        return False

    have = [m for m in rel if has_ours(m)]
    lack = [m for m in rel if not has_ours(m)]
    print(f'  我们**可能有**对应实现: {len(have)}')
    for m in have[:40]:
        print(f'    {m}')
    print(f'\n  我们**可能没有**（= 真缺口候选）: {len(lack)}')
    for m in lack[:80]:
        print(f'    {m}')

    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('# ToLua Wrap 接口面\n\n')
        f.write(f'## 全部 Wrap 类 ({len(wraps)})\n')
        for w in wraps:
            f.write(w + '\n')
        f.write(f'\n## Live2dCharWrap 邻域成员 ({len(members)})\n')
        for m in sorted(members):
            f.write(m + '\n')
        f.write(f'\n## 与 Live2D 语义相关 ({len(rel)})\n')
        for m in rel:
            f.write(m + '\n')
        f.write(f'\n## 疑似缺实现 ({len(lack)})\n')
        for m in lack:
            f.write(m + '\n')
    print(f'\n已写盘 {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
