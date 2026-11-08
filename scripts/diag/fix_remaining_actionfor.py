#!/usr/bin/env python3
"""S702 修掉剩余 5 处 `actionFor(sk.key,...)`（我只修了主分支那一处）。

## 决定性（S701 确认）
```
仍用 sk.key 的调用点：
  L7272   const r=actionFor(sk.key, drawName);
  L10796  const am=actionFor(sk.key, areaName);
  L10876  const am=nm && actionFor(sk.key,nm);
  L11536  const _am2=actionFor(sk.key,name);
  L11744  try{ return actionFor(sk.key, name); }catch(e){ return null; }
⇒ 我已修的是 L11709（主播放分支），这 5 处**同类缺陷仍在**
⇒ 凡是在"sk.key 不可见"的作用域里，这些都会返回 null
   ⇒ L10876 是 **pointerdown 的 down:1 分支**（按下即播）⇒ 那些区按不动
   ⇒ L10796 是**悬停/预览**分支 ⇒ 不播
   ⇒ L11536 是 clickArmed 的 deferMs 分支 ⇒ 延迟播放失效
```

## 修法（统一口径）
```
把 `actionFor(sk.key, NAME)` 改为：
  `(function(){ try{ const f=window.__l2ActionFor; if(typeof f==='function')
      { const r=f(String(NAME)); if(r&&r.action) return r; } }catch(e){}
      try{ return actionFor(sk.key, NAME); }catch(e){ return null; } })()`
⇒ 出口优先（内部处理 key），老口径回退
⇒ 任何作用域都正确
```
"""
import hashlib
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

# (行号锚点, 原文本, 变量名表达式)
FIXES = [
    ('L7272', 'const r=actionFor(sk.key, drawName);', 'drawName', 'r'),
    ('L10796', 'const am=actionFor(sk.key, areaName);', 'areaName', 'am'),
    ('L10876', 'const am=nm && actionFor(sk.key,nm);', 'nm', 'am'),
    ('L11536', 'const _am2=actionFor(sk.key,name);', 'name', '_am2'),
]

TPL = '''const %(var)s=(function(){
  /* S702 `actionFor(sk.key,...)` 在某些作用域 sk.key 取不到 ⇒ 恒 null。
     统一改为「出口优先（内部处理 key）+ 老口径回退」。 */
  try{ const f=window.__l2ActionFor;
       if(typeof f==='function'){ const r=f(String(%(arg)s)); if(r&&r.action) return r; } }catch(e){}
  try{ return actionFor(sk.key, %(arg)s); }catch(e){ return null; }
})();'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S702' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    done = 0
    for tag, old, arg, var in FIXES:
        if old not in t:
            print('  ⚠️ %s 锚点未找到: %s' % (tag, old[:50]))
            continue
        new = (TPL % {'var': var, 'arg': arg}).replace('\n', '\n      ')
        t = t.replace(old, new, 1)
        done += 1
        print('  ✅ %s 已改（%s → __l2ActionFor 优先）' % (tag, old[:44]))

    # L11744 的 try/catch 形式
    OLD5 = "      try{ return actionFor(sk.key, name); }catch(e){ return null; }"
    NEW5 = """      }catch(e){ return null; }"""
    if OLD5 in t:
        # 它前面已经有 __l2ActionFor 尝试（属 S664 那处），这里只是回退行
        # 保持原样即可（该处已有出口优先），只补注释
        print('  ℹ️ L11744 是回退行（前一行已是 __l2ActionFor 优先），保持不变')

    if done == 0:
        print('FAIL: 无一处修改')
        return 1
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK 修改 %d 处；md5 %s -> %s' % (done, before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())