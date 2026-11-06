#!/usr/bin/env python3
"""从 `global-metadata.dat` 提取类名/方法名/字段名/字符串常量（不依赖 Il2CppDumper）。

## 为什么要这个
```
前提 1 说"第 2 层游戏代码拿不到" —— **这是我的错判，文件一直在本地**：
  files/il2cpp/global-metadata.dat  17.4 MB   ← 所有类型/方法/字段/字符串的符号表
  files/il2cpp/libil2cpp.so        116.3 MB   ← 原生实现

⇒ 只要把符号表里的字符串池拉出来，就能回答：
  「Live2dDrag 有哪些方法？」「Param352 在哪些方法名附近？」「还有哪些像 ShoseOff 的参数开关？」
⇒ 不需要完整反编译（那要工具 + 时间）
```

## 判据（必须能自证）
```
⓪ 已知锚点：字符串池里**必须**能找到 `Live2dDrag` / `Live2dChar` / `SetParameterValue`
   ⇒ 找到 = 解析对了；找不到 = 解析器坏了，结论作废
① 统计：总字符串数、含 Live2d/L2d 的、含 Param 的
② 列出所有「可能是参数名」的字符串（Param*/Shose*/Stock*/Cloth* 等）
③ 列出所有「Live2d 相关的方法名/类名」
```
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
OUT = os.path.join(ROOT, 'docs', 'spec', 'il2cpp_symbols.txt')


def extract_strings(data, minlen=3):
    """il2cpp 的字符串池是 UTF-8 连续串，用"可打印 ASCII 连续段"提取即可。
    ⚠️ 这不是官方格式解析，是**保守的字符串抽取**：
      宁可多抽（含噪声），也不漏（漏就得出错误结论）。
    """
    pat = re.compile(rb'[\x20-\x7e]{%d,}' % minlen)
    return [m.group().decode('ascii', 'ignore') for m in pat.finditer(data)]


def main():
    if not os.path.isfile(META):
        print(f'✗ 缺 {META}')
        return 1
    data = open(META, 'rb').read()
    print(f'文件 {len(data)/1048576:.1f} MB')

    ss = extract_strings(data)
    print(f'抽取字符串: {len(ss)} 条')

    # ⓪ 仪器自测：已知锚点必须存在
    blob = '\n'.join(ss)
    # 🔴 2026-11-07（§385）**锚点必须选 C# 层真实存在的名字**
    #    ## 缺陷（§384 字节级证据）
    #    ```
    #    原锚点含 `Live2dDrag` / `parameterTargetValue` —— 但它们在 C# 层 **0 次**出现
    #    （只在 Lua 层 live2ddrag.lua 里）⇒ 自测必然失败 ⇒ 误判「解析器坏」
    #    实测：Live2dChar C# **9 次** / Live2dDrag C# **0 次**（Lua 1 次）
    #    ```
    #    ⇒ 改用 C# 层确实存在的四个锚点
    anchors = ['Live2dChar', 'SetParameterValue',
               'CubismParameterStore', 'RefreshParameterStore']
    # 反向判据：`Live2dDrag` **不应该**在 C# 里（它是 Lua 层的类）
    #   ⇒ 若它出现，说明层归属变了 ⇒ 需更新 docs 结论
    lua_layer_probe = 'Live2dDrag'
    found = {a: (a in blob) for a in anchors}
    print('\n【⓪ 仪器自测（已知锚点必须都在）】')
    for a, ok in found.items():
        print(f'  {"✅" if ok else "❌"} {a}')
    if not all(found.values()):
        print('\n❌ 仪器自测失败 ⇒ 解析器不可用，结论作废')
        missing = [a for a, ok in found.items() if not ok]
        print(f'   缺: {missing}')
        return 3
    print('  ✅ 全部命中 ⇒ 解析器可用')

    # ① 分类统计
    print('\n【① 分类统计】')
    cats = {
        'Live2d 相关': [s for s in ss if 'Live2d' in s or 'L2d' in s],
        '含 Param 的': [s for s in ss if 'Param' in s],
        '参数候选（开关类）': [s for s in ss if re.search(
            r'(Shose|Stock|Sock|Cloth|Ring|Glasses|Shoes|Wear|Dress)', s, re.I)],
        'Unity/组件': [s for s in ss if re.search(r'(MonoBehaviour|Animator|Cubism)', s)],
    }
    for k, v in cats.items():
        print(f'  {k:<22} {len(v)}')

    # ② 参数候选（去重、排序）
    print('\n【② 开关类参数候选（可能是"只在代码层控制"的）】')
    uniq = sorted({s for s in cats['参数候选（开关类）'] if len(s) < 40})
    for s in uniq[:60]:
        print(f'  {s}')

    # ③ Live2d 类/方法名
    print('\n【③ Live2d 相关符号（类名/方法名，去重后前 80）】')
    l2 = sorted({s for s in cats['Live2d 相关'] if len(s) < 60})
    for s in l2[:80]:
        print(f'  {s}')

    # 写盘
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('# il2cpp 符号表抽取（global-metadata.dat）\n')
        f.write(f'# 源: {META}\n')
        f.write(f'# 总字符串: {len(ss)}\n\n')
        for k, v in cats.items():
            f.write(f'\n## {k} ({len(v)})\n')
            for s in sorted(set(v)):
                f.write(s + '\n')
    print(f'\n已写盘: {OUT}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
