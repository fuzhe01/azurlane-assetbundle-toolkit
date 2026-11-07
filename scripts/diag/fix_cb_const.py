#!/usr/bin/env python3
"""S665 修最后一环：`cb` 是 `const`，我的 `cb=null` 抛 TypeError 被静默吞掉。

## 决定性（代码核实）
```
L11551: `{ const cb=cd || costumeHitAt(...)`      ← **const**
L11654: `if(cb && (function(){ ... })()){ cb=null; }`   ← 对 const 重新赋值
⇒ **TypeError: Assignment to constant variable** 
⇒ 而 onUp 外层有 `try{...}catch(e){}` ⇒ 被静默吞掉
⇒ 现象：pill 仍显示装扮文案、动作不播、`__l2ActionFor` 零调用
⇒ 与 S659/S662 全部实测吻合
```

## 修法（两处，最小改动）
```
① 把 `const cb=` 改成 `let cb=`
   ⇒ 同块内后续都是读它，改成 let 不影响语义
② 保留 S661 判据（它对：用 name + __l2Rows 判同区）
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
    if 'S665' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """      { const cb=cd || costumeHitAt(e.clientX,e.clientY,freshGeo());"""
    NEW = """      /* ═══ 🔴 S665 `cb` 必须 `let`，否则 S661 的 `cb=null` 抛 TypeError ═══
         ## 决定性（代码核实 + 实测吻合）
         ```
         原写 `const cb=cd || costumeHitAt(...)`  ⇒ **const**
         S661 判据里 `cb=null` ⇒ **TypeError: Assignment to constant variable**
         ⇒ onUp 外层 `try{...}catch(e){}` **静默吞掉**
         ⇒ 现象：pill 仍显示装扮文案 · 动作不播 · `__l2ActionFor` 零调用
         ⇒ 与 S659/S662 全部实测完全吻合
         ```
         ## 修法：改成 `let`（同块内后续都只是读它，语义不变） */
      { let cb=cd || costumeHitAt(e.clientX,e.clientY,freshGeo());"""

    if OLD not in t:
        print('FAIL: cb 定义锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())