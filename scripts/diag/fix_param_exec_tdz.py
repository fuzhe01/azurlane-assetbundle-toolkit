#!/usr/bin/env python3
"""S567 修 TDZ：`paramExec` 定义在 L8366，`_applyListenerChange` 在 L2784 引用它。

## TDZ 事故（本轮第 11 次「静默吞错」）
```
L2784  try{ paramExec.put(String(pid), v, P_STATE); }catch(e){ continue; }
L8366  const paramExec=(()=>{ ... })()          ← 定义在后面！
⇒ 执行 L2784 时 `paramExec` 处于 **TDZ** ⇒ ReferenceError
⇒ 而 `catch(e){ continue; }` **静默吞掉** ⇒ 看起来"写了但没进 pins"
⇒ 探针实测 pin=None（确实没写），但没有任何报错信息
```

## 修法（两条，都要）
```
① 改用**延迟查找**：`window.__l2ParamExecExport` 出口（在 L8366 之后注册）
   ⇒ 若未就绪则记诊断，不静默
② 关键：**不能吞掉 TDZ** —— catch 里必须记 `window.__l2ChangeErr`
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
    if 'S567' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = ('            try{ paramExec.put(String(pid), v, P_STATE); }catch(e){ continue; }')
    NEW = '''            /* ═══ 🔴 S567 不能用 `paramExec` 直接引用（TDZ）═══
               ## 事故
               ```
               `paramExec` 定义在 L8366，本行在 L2784 ⇒ 执行时处于 **TDZ**
               ⇒ ReferenceError ⇒ 而 `catch(e){continue}` **静默吞掉**
               ⇒ 探针看到 pin=None 但没有任何报错（本轮第 11 次「静默吞错」）
               ```
               ## 修法
               ```
               ① 走延迟出口 `window.__l2ParamExec`（在 paramExec 定义后注册）
               ② catch 里**必须记诊断**，不能空 continue
               ``` */
            {
              let _pe=null;
              try{ _pe=window.__l2ParamExec||null; }catch(e){}
              if(!_pe){
                try{ window.__l2ChangeErr='NO_PARAM_EXEC(pid='+String(pid)+')'; }catch(e){}
                continue;
              }
              try{
                _pe.put(String(pid), v, window.__l2PState||30);
                nApplied++;
              }catch(e){
                try{ window.__l2ChangeErr='PUT_FAIL:'+String(e).slice(0,120); }catch(e2){}
                continue;
              }
            }'''

    if OLD not in t:
        print('FAIL: paramExec.put anchor not found')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 删掉原来紧随其后的 nApplied++（避免重复计数）
    OLD2 = '''            }
            nApplied++;
            detail.push({p:String(pid), op:op, d:val, got:+v.toFixed(4),'''
    NEW2 = '''            }
            detail.push({p:String(pid), op:op, d:val, got:+v.toFixed(4),'''
    if OLD2 in t:
        t = t.replace(OLD2, NEW2, 1)
    else:
        print('WARN: nApplied++ 锚点未找到（可能已改）')

    # 在 paramExec 定义之后注册出口
    anchor = '    const paramExec=(()=>{'
    if anchor not in t:
        print('WARN: paramExec anchor 未找到')
    else:
        # 找该 IIFE 闭合
        lines = t.split('\n')
        si = None
        for i, l in enumerate(lines):
            if 'const paramExec=(()=>{' in l:
                si = i
                break
        depth = 0
        ei = None
        for i in range(si, len(lines)):
            depth += lines[i].count('{') - lines[i].count('}')
            if depth <= 0 and i > si:
                ei = i
                break
        if ei:
            lines[ei + 1:ei + 1] = [
                '    /* S567 延迟出口：供前面（L2784 附近）的 listener_data.change 使用 */',
                '    try{ window.__l2ParamExec=paramExec; window.__l2PState=P_STATE; }catch(e){}',
            ]
            t = '\n'.join(lines)
            print('已在 paramExec 定义后（L%d）注册出口' % (ei + 2))

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())