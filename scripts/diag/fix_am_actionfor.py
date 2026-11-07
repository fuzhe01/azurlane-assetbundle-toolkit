#!/usr/bin/env python3
"""S664 修最后一环：`actionFor(sk.key, name)` 恒 null ⇒ 动作分支永不成立。

## 决定性证据（S655/S662 实测）
```
`window.__l2ActionFor('TouchIdle1')` → {"action":"touch_idle1","type":2,...}  ✅
`actionFor(sk.key, 'TouchIdle1')`（L11709）→ **null**                          ❌
⇒ 该作用域 `sk.key` 取不到值 ⇒ am 恒 null
⇒ L11710 `if(am && am.action) return fireTrigger(am, name, isDrag);` **永不执行**
⇒ 这就是"cb 已清空（S661 生效）但动作仍不播"的最后一环
```

## 影响面（不止 ougen_8）
```
`actionFor(sk.key, ...)` 在产品里出现 L10796 / L10876 / L11536 / L11709 等多处
⇒ 若 sk.key 在这些作用域都取不到 ⇒ **所有"点判定区播动作"都可能失效**
⇒ 但 S652 实测 TouchHead 能播（走 `_std` 兜底，不经过 am）
   ⇒ 说明只有"非标准三区且依赖 ACTION_MAP"的那些区受影响
   ⇒ ougen_8 的 TouchIdle1/7/20/14 正是这一类
```

## 修法
```
L11709 改用 `window.__l2ActionFor(name)`（产品只读出口，内部处理 key）
⇒ 保留 actionFor 作为回退（若某处 sk.key 可见）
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
    if 'S664' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """      const am = name ? actionFor(sk.key, name) : null;"""
    NEW = """      /* ═══ 🔴 S664 修最后一环：`actionFor(sk.key,name)` 恒 null ═══
         ## 决定性证据（S655/S662 实测）
         ```
         window.__l2ActionFor('TouchIdle1') → {"action":"touch_idle1","type":2}  ✅
         actionFor(sk.key,'TouchIdle1')     → **null**                          ❌
         ⇒ 该作用域 sk.key 取不到值 ⇒ am 恒 null
         ⇒ 下面 `if(am && am.action) return fireTrigger(...)` **永不执行**
         ⇒ 这就是"cb 已清空（S661 生效）但动作仍不播"的最后一环
         ```
         ## 影响面
         ```
         S652 实测 TouchHead 能播 ⇒ 它走 `_std` 兜底（不经 am）
         ⇒ 只有"非标准三区 + 依赖 ACTION_MAP"的区受影响
         ⇒ ougen_8 的 TouchIdle1/7/20/14 正是这一类 ⇒ **用户报的"很多判定区效果不对"**
         ```
         ## 修法：优先用只读出口（内部处理 key），actionFor 作回退 */
      const am = (function(){
        if(!name) return null;
        try{
          const f=window.__l2ActionFor;
          if(typeof f==='function'){
            const r=f(String(name));
            if(r && r.action) return r;
          }
        }catch(e){}
        try{ return actionFor(sk.key, name); }catch(e){ return null; }
      })();"""

    if OLD not in t:
        print('FAIL: am 锚点未找到')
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