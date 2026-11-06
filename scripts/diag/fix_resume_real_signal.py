#!/usr/bin/env python3
"""§340 修 §336 的错：`__l2Paused` 恒 false ⇒ 我那段边沿检测是**死代码**。

## 缺陷（本轮实测）
```
全文件扫描 `__l2Paused`：**0 处写入 `=true`**
  只在 4 处被**读取**（L2083 / L2104 / L8548 / L11276）
⇒ `_nowPaused` 恒 false
⇒ `_wasPausedForRearm===true && _nowPaused===false` **永假**
⇒ 我 §336 那段边沿检测是**死代码**，从来没跑过
```

**⇒ 这是「用一个不存在的信号做守卫」—— 与 §339 的 `typeof` 恒假同族，只是这次连变量都存在、只是永不变化。**

## 本页真实暂停信号
```
`_paused`（L4133 声明）、`setPaused(on)`（L4199-4204）
  L4200  `if(_paused===on) return;`      ← **天然的边沿门**
  L4201  `_paused=on;`                   ← **真正的状态跳变点**
调用点：L4208（拖动即暂停）、L4214（松手继续）、L4217/4218（cancel/change）
```

## 修法
```
① 删掉 §336 那段（用 __l2Paused 的边沿检测）—— 死代码
② 在 `setPaused` 的 L4201（`_paused=on;`）之后补「恢复时重排」：
     if(!on) armIdleAutoTimer();       // on=false = 恢复
   ⚠️ L4200 的 `if(_paused===on) return;` 已保证**只有真跳变才走到这里**
      ⇒ 天然边沿，不需要另加状态变量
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
    if '§340' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # ── ① 删掉 §336 那段（从 §336 注释头到 `_wasPausedForRearm=_nowPaused;`）──
    si = None
    for i, l in enumerate(lines):
        if '§336' in l and '边沿触发' in l:
            si = i
            break
    if si is None:
        print('✗ 找不到 §336 段')
        return 1
    ei = None
    for k in range(si, min(si + 20, len(lines))):
        if '_wasPausedForRearm=_nowPaused;' in lines[k]:
            ei = k
            break
    if ei is None:
        print('✗ 找不到 §336 段尾')
        return 1
    print(f'删除 §336 段: L{si+1} ~ L{ei+1}（{ei-si+1} 行）')
    ind = len(lines[si]) - len(lines[si].lstrip())
    tail = '\r' if lines[si].endswith('\r') else ''
    lines[si:ei + 1] = [
        (' ' * ind + "/* 🔴 2026-11-06（§340）**删掉 §336 的死代码边沿检测**") + tail,
        (' ' * ind + "   ## 为什么删（本轮实测）") + tail,
        (' ' * ind + "   ```") + tail,
        (' ' * ind + "   全文件扫描 `__l2Paused`：**0 处写入 =true**，只在 4 处被**读取**") + tail,
        (' ' * ind + "   ⇒ `_nowPaused` 恒 false ⇒ 边沿条件永假 ⇒ 这段**从来没跑过**") + tail,
        (' ' * ind + "   ⇒ 这是「用一个**永不变化**的信号做守卫」—— 与 §339 的 typeof 恒假同族") + tail,
        (' ' * ind + "   ```") + tail,
        (' ' * ind + "   ## 真实暂停信号是 `_paused` / `setPaused(on)`（L4199-4204）") + tail,
        (' ' * ind + "   重排已改到 `setPaused` 内部（见 L4201 之后） */") + tail,
    ]

    # ── ② 在 setPaused 的 `_paused=on;` 之后补 ──
    t2 = None
    for i, l in enumerate(lines):
        if 'const setPaused=(on)=>{' in l:
            t2 = i
            break
    if t2 is None:
        print('✗ 找不到 setPaused')
        return 1
    tgt = None
    for k in range(t2, min(t2 + 8, len(lines))):
        if '_paused=on;' in lines[k]:
            tgt = k
            break
    if tgt is None:
        print('✗ 找不到 _paused=on;')
        return 1
    ind2 = len(lines[tgt]) - len(lines[tgt].lstrip())
    tail2 = '\r' if lines[tgt].endswith('\r') else ''
    print(f'setPaused 的跳变点: L{tgt+1}')
    lines.insert(tgt + 1,
                 (' ' * ind2 + "/* 🔴 2026-11-06（§340）**从暂停恢复 ⇒ 重排 30s**（真源 `mainbasepainting.lua:567 _Resume`）") + tail2)
    lines.insert(tgt + 2,
                 (' ' * ind2 + "   ⚠️ 上一条 `if(_paused===on) return;` 已保证这里是**真跳变** ⇒ 天然边沿") + tail2)
    lines.insert(tgt + 3,
                 (' ' * ind2 + "   ⚠️ 不能用 `window.__l2Paused`：全文件 **0 处写入** =true ⇒ 恒 false ⇒ 守卫永假 */") + tail2)
    lines.insert(tgt + 4,
                 (' ' * ind2 + "if(!on){ try{ window.__l2ArmIdleAuto&&window.__l2ArmIdleAuto(); }catch(e){} }") + tail2)

    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    print(f'   _wasPausedForRearm 残留: {out.count("_wasPausedForRearm")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())