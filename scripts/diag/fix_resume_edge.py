#!/usr/bin/env python3
"""§336 修 §335 引入的回归：`:567 _Resume` 重排点被放在**每帧都执行**的 else 里。

## 缺陷（本轮实测）
```
§335 把重排插在 L4260 的 `}else{` 分支里
而这个 else 是 `if(_paused){...}else{...}` 的 else
⇒ **非暂停时每帧都执行** ⇒ 每帧 `clearTimeout` + `setTimeout`
⇒ 定时器**永远数不满 30 秒** ⇒ 实测 fired=0、log=0
```

**⇒ 这是「把边沿触发写在电平判断里」的典型错误。**
**⇒ 真源 `_Resume` 是「从暂停恢复」的**那一刻**，不是「处于非暂停」的每一帧。**

## 修法（边沿触发）
```
用一个 `_wasPausedForRearm` 记录上一帧的暂停态
只在 `上一帧===true && 本帧===false` 的那一刻重排
```

## 判据
```
修后：armed=true、等 46 秒 fired≥1、log≥1
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_wasPausedForRearm' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # 找 §335 那段的 `try{ window.__l2ArmIdleAuto&&...`
    tgt = None
    for i, l in enumerate(lines):
        if '§335' in l and '_Resume' in l:
            tgt = i
            break
    if tgt is None:
        print('✗ 找不到 §335 注释头')
        return 1
    # 找该段后的那行调用
    call = None
    for k in range(tgt, min(tgt + 14, len(lines))):
        if '__l2ArmIdleAuto&&' in lines[k]:
            call = k
            break
    if call is None:
        print('✗ 找不到调用行')
        return 1
    ind = len(lines[call]) - len(lines[call].lstrip())
    tail = '\r' if lines[call].endswith('\r') else ''
    print(f'注释头 L{tgt+1}，调用 L{call+1}（缩进 {ind}）')

    NEW = []
    for s in [
        "/* 🔴 2026-11-06（§336）**改成边沿触发** —— 修 §335 的回归",
        "   ## 缺陷（实测）",
        "   §335 把重排插在 `if(_paused){...}else{...}` 的 **else** 里",
        "   ⇒ **非暂停时每帧都执行** ⇒ 每帧 clearTimeout + setTimeout",
        "   ⇒ 定时器永远数不满 30 秒 ⇒ fired=0、log=0",
        "   ## 真源语义",
        "   `mainbasepainting.lua:567 _Resume` = 「**从暂停恢复**」的那一刻，",
        "   不是「处于非暂停」的每一帧 ⇒ 必须**边沿触发**",
        "   ## 判据：`上一帧暂停 && 本帧非暂停` 才重排 */",
        "const _nowPaused=!!window.__l2Paused;",
        "if(_wasPausedForRearm===true && _nowPaused===false){",
        "  try{ window.__l2ArmIdleAuto&&window.__l2ArmIdleAuto(); }catch(e){}",
        "}",
        "_wasPausedForRearm=_nowPaused;",
    ]:
        NEW.append((' ' * ind + s) + tail)

    lines[call:call + 1] = NEW
    out = '\n'.join(lines)

    # 需要一个模块级变量声明
    if '_wasPausedForRearm' in out and 'let _wasPausedForRearm' not in out:
        # 在 `let _idleAutoTimer=null;` 旁声明
        for i, l in enumerate(out.split('\n')):
            if 'let _idleAutoTimer=null;' in l:
                LL = out.split('\n')
                tail2 = '\r' if LL[i].endswith('\r') else ''
                LL.insert(i + 1,
                          "    let _wasPausedForRearm=false;   /* §336：边沿检测用（记录上一帧的暂停态） */" + tail2)
                out = '\n'.join(LL)
                break

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改为边沿触发  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())