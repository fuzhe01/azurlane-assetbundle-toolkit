#!/usr/bin/env python3
"""S480 修 `idleSet` 未定义：改用产品出口 `window.__l2IdleSet()`（index.html L4478）。

## 实证
```
产品 L2440  const idleSet=new Set(...)          ← 产品内部作用域，探针看不到
产品 L4478  window.__l2IdleSet=()=>{ ... }      ← **已暴露的出口**
探针里 `idleSet` 出现 4 次，但 **0 次声明** ⇒ 引用即 ReferenceError ⇒ EVALERR
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'

OLD = """    const grpBefore=st().grp;"""
NEW = """    /* S480 `idleSet` 在产品内部作用域、探针看不到 ⇒ 用已暴露的出口
       （index.html L4478 `window.__l2IdleSet=()=>{...}`） */
    let _idleSet=new Set();
    try{
      if(typeof window.__l2IdleSet==='function'){
        const _a=window.__l2IdleSet()||[];
        _idleSet=new Set(_a.map(x=>String(x)));
      } else { out.headClick_idleSetSrc='missing:__l2IdleSet'; }
    }catch(e){ out.headClick_idleSetSrc='ERR:'+e; }
    const grpBefore=st().grp;"""

OLD2 = "      const a1 = idleSet.has(grpBefore);"
NEW2 = "      const a1 = _idleSet.size ? _idleSet.has(grpBefore) : (grpBefore==='idle');"


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S480' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    n = 0
    if OLD in text.replace('\r\n', '\n'):
        text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)
        n += 1
    if OLD2 in text.replace('\r\n', '\n'):
        text = text.replace(OLD2.replace('\n', nl), NEW2.replace('\n', nl), 1)
        n += 1
    # a3 同样
    old3 = "      const a3 = idleSet.has(grpAfter);"
    new3 = "      const a3 = _idleSet.size ? _idleSet.has(grpAfter) : (grpAfter==='idle');"
    if old3 in text.replace('\r\n', '\n'):
        text = text.replace(old3.replace('\n', nl), new3.replace('\n', nl), 1)
        n += 1
    if n == 0:
        print('FAIL: no anchor matched')
        return 1
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK patched %d point(s); md5 -> %s' % (n, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())