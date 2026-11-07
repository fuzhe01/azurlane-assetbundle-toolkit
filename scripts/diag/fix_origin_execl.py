#!/usr/bin/env python3
"""S583 修原实现的真缺陷：`execL` 是**对象**，被当**函数**调用 ⇒ TypeError。

## 决定性证据（S582 插桩）
```
__l2LADbgArr 最后几项：
  "match param=dxbz4 hit=touchdrag3 val=1"   ← 匹配完全正确
  "put-fail:TypeError: execL is not a function"  ← **写入时炸**
  "done n=0"
⇒ 原实现每一步都对，只有最后写 core 那步把 `paramExec` 对象当函数调
```

## 根因
```
L2894  const execL=(window.__l2ParamExecRef && window.__l2ParamExecRef()) || null;
L8627  window.__l2ParamExecRef=()=>paramExec;      ← 返回 **paramExec 对象**
L2957  try{ if(execL){ execL(tgt, v, P_STATE); n++; } }
        ⇒ 调用对象 ⇒ **TypeError** ⇒ 被 catch(e){} 静默吞掉 ⇒ n 不涨
```

## 修法（用已存在的正确出口）
```
L8630 已注册 `window.__l2ParamExecPut=(pid,v,prio)=>paramExec.put(pid,v,prio)`
⇒ 把 L2894 改成取这个函数出口；L2957 直接调用它
⇒ 同时**不再静默**：catch 里记诊断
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
    if 'S583' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """        const execL=(window.__l2ParamExecRef && window.__l2ParamExecRef()) || null;"""
    NEW = """        /* ═══ 🔴 S583 修原实现的真缺陷：`__l2ParamExecRef()` 返回的是
           **paramExec 对象**，而下面把它当**函数**调用 ⇒ TypeError
           ⇒ 被 `catch(e){}` 静默吞掉 ⇒ `n` 恒 0 ⇒ 该行"命中但没写入"
           ## 决定性证据（S582 插桩，__l2LADbgArr）
           ```
           "match param=dxbz4 hit=touchdrag3 val=1"        ← 匹配完全正确
           "put-fail:TypeError: execL is not a function"   ← 写入时炸
           "done n=0"
           ```
           ## 修法：改用已存在的正确出口 `window.__l2ParamExecPut(pid,v,prio)`
           （在 L8630 定义处注册：`(pid,v,prio)=>paramExec.put(pid,v,prio)`） */
        const execL=(typeof window.__l2ParamExecPut==='function')
                    ? window.__l2ParamExecPut : null;"""

    if OLD not in t:
        print('FAIL: execL anchor not found')
        return 1
    t = t.replace(OLD, NEW, 1)

    OLD2 = """              try{ if(execL){ execL(tgt, v, (window.__l2PSTATE||30)); n++; _d581('put '+tgt+'='+v); }
                   else { _d581('no-execL'); } }catch(e){ _d581('put-fail:'+String(e).slice(0,60)); }"""
    NEW2 = """              if(!execL){
                _d581('no-execL');
                try{ window.__l2ListenerErr='NO_EXEC(pid='+String(tgt)+')'; }catch(e0){}
                continue;
              }
              try{
                execL(tgt, v, (window.__l2PSTATE||30));
                n++; _d581('put '+tgt+'='+v);
              }catch(e){
                /* S583 不再静默：把错误写出来 */
                _d581('put-fail:'+String(e).slice(0,80));
                try{ window.__l2ListenerErr='PUT_FAIL:'+String(e).slice(0,120); }catch(e2){}
              }"""
    if OLD2 not in t:
        print('FAIL: put anchor not found')
        return 1
    t = t.replace(OLD2, NEW2, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())