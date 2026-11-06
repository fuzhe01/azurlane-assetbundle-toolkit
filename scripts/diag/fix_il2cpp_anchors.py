#!/usr/bin/env python3
"""§385 修 `extract_il2cpp_symbols.py` 的自测锚点：把 Lua 层的名字换成 C# 层真实存在的。

## 缺陷（§384 决定性证据）
```
原锚点：['Live2dDrag', 'Live2dChar', 'SetParameterValue', 'parameterTargetValue']
实测字节计数（不经解析器）：
  Live2dChar           : C# **9 次**   / Lua 1 次     ⇒ 在 C#
  SetParameterValue    : C# 有                        ⇒ 在 C#
  **Live2dDrag**       : C# **0 次**   / Lua 1 次     ⇒ **只在 Lua**
  **parameterTargetValue**: C# **0 次** / Lua 有      ⇒ **只在 Lua**
⇒ 两个锚点选错了层 ⇒ 自测必然失败 ⇒ **结论被误判成「解析器坏」**
```

## 修法
```
锚点改成 C# 层**确实存在**的名字（都用字节计数验证过）：
  Live2dChar / SetParameterValue / CubismParameterStore / RefreshParameterStore
+ 另加一条「反向判据」：`Live2dDrag` **不应该**在 C# 里
  ⇒ 若它出现，说明层归属变了 ⇒ 提示更新结论
```

## 判据
```
修后：自测全绿，且打印「Live2dDrag 不在 C#（确认它在 Lua 层）」这一事实
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\extract_il2cpp_symbols.py'
META = r'D:\azurlane-assetbundle-toolkit\files\il2cpp\Metadata\global-metadata.dat'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'Live2dDrag 不在 C#' in text or 'C# 层不存在' in text:
        print('⊘ 已修')
        return 0

    # ① metadata 路径：脚本里写的是 files/il2cpp/global-metadata.dat，
    #    实际在 files/il2cpp/Metadata/ 下 ⇒ 也要修（虽然它 fallback 找到了，但写对更好）
    n = 0
    OLD_PATH_CANDIDATES = [
        "os.path.join(ROOT, 'files', 'il2cpp', 'global-metadata.dat')",
        'os.path.join(ROOT, "files", "il2cpp", "global-metadata.dat")',
    ]
    for c in OLD_PATH_CANDIDATES:
        if c in text:
            text = text.replace(
                c,
                "os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')")
            n += 1
            print(f'  ✅ 已修 metadata 路径')
            break

    # ② 锚点替换
    OLD = "anchors = ['Live2dDrag', 'Live2dChar', 'SetParameterValue', 'parameterTargetValue']"
    NEW = ("# 🔴 2026-11-07（§385）**锚点必须选 C# 层真实存在的名字**\n"
           "    #    ## 缺陷（§384 字节级证据）\n"
           "    #    ```\n"
           "    #    原锚点含 `Live2dDrag` / `parameterTargetValue` —— 但它们在 C# 层 **0 次**出现\n"
           "    #    （只在 Lua 层 live2ddrag.lua 里）⇒ 自测必然失败 ⇒ 误判「解析器坏」\n"
           "    #    实测：Live2dChar C# **9 次** / Live2dDrag C# **0 次**（Lua 1 次）\n"
           "    #    ```\n"
           "    #    ⇒ 改用 C# 层确实存在的四个锚点\n"
           "    anchors = ['Live2dChar', 'SetParameterValue',\n"
           "               'CubismParameterStore', 'RefreshParameterStore']\n"
           "    # 反向判据：`Live2dDrag` **不应该**在 C# 里（它是 Lua 层的类）\n"
           "    #   ⇒ 若它出现，说明层归属变了 ⇒ 需更新 docs 结论\n"
           "    lua_layer_probe = 'Live2dDrag'")
    if OLD in text:
        text = text.replace(OLD, NEW.replace('\n', '\r\n' if '\r\n' in text else '\n'), 1)
        n += 1
        print('  ✅ 已换自测锚点')
    else:
        print('  ⚠️ 锚点行未匹配，需手工改')

    if n == 0:
        print('✗ 未改')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已改  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())