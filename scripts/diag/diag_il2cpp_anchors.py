#!/usr/bin/env python3
"""§384 核实：`global-metadata.dat` 里**到底有没有** `Live2dDrag` / `parameterTargetValue`。

## 背景（阶段0.5 的核心问题）
```
`extract_il2cpp_symbols.py` 自测失败：
  ✅ Live2dChar         （类名有）
  ✅ SetParameterValue  （方法名有）
  ❌ Live2dDrag         （**没有**）
  ❌ parameterTargetValue（**没有**）

⇒ 两种可能：
   A. 解析器坏了（但那两个锚点能找到 ⇒ 解析器基本可用）
   B. **这两个名字真的不在 C# 层** ⇒ 它们在 **Lua 层**（live2ddrag.lua 里的）
```

## 判据（决定性）
```
① 直接用**字节搜索**（不经过任何解析器）在 metadata 里找这几个名字
   ⇒ 排除「解析器漏读」
② 检查大小写变体：`Live2DDrag` / `live2ddrag` / `L2DDrag` 等
③ 对照 Lua 侧：这些名字是否出现在 `live2ddrag.lua`
```
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'

TARGETS = [
    'Live2dChar', 'Live2dDrag', 'Live2DDrag', 'Live2dCharWrap',
    'SetParameterValue', 'parameterTargetValue', 'ParameterTargetValue',
    'CubismParameterStore', 'RefreshParameterStore', 'AddParameterValue',
    'ChangeParameterData', 'GetTouchPart', 'SetTouchParts',
    'ShoseOff', 'Param352', 'Stock1', 'Stock2', 'touch_drag1',
    'Live2dPainting', 'Live2dExtend', 'Live2dConst',
]


def main():
    if not os.path.isfile(META):
        print(f'✗ metadata 不存在: {META}')
        return 2
    data = open(META, 'rb').read()
    print(f'metadata: {len(data)} B（{len(data)/1048576:.1f} MB）')
    print('\n=== ① 字节级搜索（不经任何解析器）===')
    print(f'{"名字":28s} {"metadata":>10s}  {"lua":>6s}')
    print('-' * 52)
    lua_txt = ''
    if os.path.isfile(LUA):
        lua_txt = open(LUA, encoding='utf-8', errors='ignore').read()
    for name in TARGETS:
        in_meta = data.count(name.encode('utf-8'))
        in_lua = lua_txt.count(name) if lua_txt else -1
        print(f'{name:28s} {in_meta:>10d}  {in_lua:>6d}')

    print('\n=== ② 大小写/下划线变体（Live2d 相关）===')
    import re
    # 直接在字节里找所有含 "ive2d" 的可打印序列，统计去重后的 30 个
    found = set()
    for m in re.finditer(rb'[A-Za-z_][A-Za-z0-9_]{3,40}', data):
        s = m.group(0).decode('latin-1', 'ignore')
        if 'ive2d' in s or 'ive2D' in s or 'L2D' in s:
            found.add(s)
    print(f'  含 ive2d/L2D 的标识符共 {len(found)} 个，前 30：')
    for s in sorted(found)[:30]:
        print(f'    {s}')

    print('\n=== ③ 判据 ===')
    a = data.count(b'Live2dChar')
    b = data.count(b'Live2dDrag')
    lua_drag = lua_txt.count('Live2dDrag') if lua_txt else -1
    if a > 0 and b == 0:
        print('  ⇒ **两个锚点一个有一个没有** ⇒ 解析器没错，是**这两个名字不在 C# 层**')
        print(f'  ⇒ `Live2dChar` 在 C#（{a} 次），`Live2dDrag` 不在（{b} 次）')
        if lua_drag > 0:
            print(f'  ⇒ 而 `Live2dDrag` 在 Lua 里有 {lua_drag} 次 ⇒ **它是 Lua 层的类**')
        print('  ⇒ 结论：**「参数控制逻辑在 C#」这个前提不成立** ——')
        print('     `Live2dDrag` 与 `parameterTargetValue` 都在 **Lua 层**（live2ddrag.lua）')
    else:
        print(f'  ⇒ 两者都{a > 0 and b > 0} ⇒ 需进一步查')
    return 0


if __name__ == '__main__':
    sys.exit(main())