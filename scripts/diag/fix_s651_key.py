#!/usr/bin/env python3
"""S656 修 S651 的失败原因：`actionFor(sk.key,...)` 在该作用域拿不到 key（null）。

## 决定性（S655 实测）
```
`__l2ActionFor('TouchIdle1')` → {"action":"touch_idle1","type":2,...}  ✅
`actionFor(sk.key,'TouchIdle1')`（S651 里）→ null                        ❌
⇒ `__l2ActionFor` 是**只读出口**（L7254-7270），它内部用**正确的 key**
⇒ S651 里 `sk.key` 为 undefined/空 ⇒ 判据恒 false ⇒ cb 未清空 ⇒ 装饰热区仍抢占
```

## 修法
```
S651 改用 `window.__l2ActionFor(name)`（产品自己透出的同源出口）
⇒ 拿到 action ⇒ 说明本区该播动作 ⇒ 再判 cb 是否跨区 ⇒ 是则 cb=null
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
    if 'S656' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """        if(cb && (function(){
             /* 本区是否有 action：优先用 actionFor（产品同源），失败再查 rows */
             try{
               const _nm651=name;
               if(!_nm651) return false;
               const _am651=(typeof actionFor==='function')
                   ? actionFor(sk.key,_nm651) : null;
               if(!(_am651 && _am651.action)) return false;"""

    NEW = """        if(cb && (function(){
             /* ═══ 🔴 S656 改口径：`actionFor(sk.key,...)` 在该作用域拿不到 key ═══
                ## 决定性（S655 实测）
                ```
                window.__l2ActionFor('TouchIdle1') → {"action":"touch_idle1","type":2}  ✅
                actionFor(sk.key,'TouchIdle1')     → null                              ❌
                ⇒ S651 里 `sk.key` 为 undefined/空 ⇒ 判据恒 false ⇒ cb 未清空
                ⇒ 装扮热区仍抢占 ⇒ 用户点 TouchIdle1 不播动作
                ```
                ## 修法：改用产品只读出口 `__l2ActionFor`（同源，key 正确） */
             try{
               const _nm656=name;
               if(!_nm656) return false;
               let _am656=null;
               try{
                 const _f656=window.__l2ActionFor;
                 if(typeof _f656==='function') _am656=_f656(String(_nm656));
               }catch(e){}
               if(!(_am656 && _am656.action) && typeof actionFor==='function'){
                 /* 退路：老口径（若 sk.key 恰好在作用域内可用） */
                 try{ _am656=actionFor(sk.key,_nm656); }catch(e){}
               }
               if(!(_am656 && _am656.action)) return false;"""

    if OLD not in t:
        print('FAIL: S651 块未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 后续变量名统一（原代码里用 _nm651/_am651/_own651/_self651/_rows651/_r651）
    t = t.replace('const _own651=String((cb&&cb.owner)||cb._owner||\'\').toLowerCase();',
                  'const _own656=String((cb&&(cb.owner||cb._owner))||\'\').toLowerCase();')
    t = t.replace('const _self651=String(_nm651).toLowerCase();',
                  'const _self656=String(_nm656).toLowerCase();')
    t = t.replace('if(_own651 && _own651===_self651) return false;',
                  'if(_own656 && _own656===_self656) return false;')
    t = t.replace('const _rows651=(KEY2ROWS_CACHE[sk.key])||[];',
                  'const _rows656=(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||[];')
    t = t.replace('for(const _r651 of _rows651){',
                  'for(const _r656 of _rows656){')
    t = t.replace("if(String(_r651.draw||'').toLowerCase()!==_self651) continue;",
                  "if(String(_r656.draw||'').toLowerCase()!==_self656) continue;")
    t = t.replace("if(String(_r651.param||'')===String(cb.id||'')) return false;  /* 同区 */",
                  "if(String(_r656.param||'')===String(cb.id||'')) return false;  /* 同区 */")

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())