#!/usr/bin/env python3
"""S581 在原实现内部插桩（逐行记录退出点），定位 ret=false 的原因。

## 方式
```
不改产品代码的语义，只加**旁路诊断**：
  在 `_listenerApplyFor` 内的每个 continue/return 前写 `window.__l2LADbg`
  （只在诊断开关打开时写，不影响正常路径）
⇒ 这样能精确看到卡在哪一行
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
    if 'S581' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # 在 _listenerApplyFor 的入口 + 关键分支加诊断
    OLD = """    const _listenerApplyFor=(evName, ctx)=>{
      try{
        if(!ctx) return false;
        const rows=((KEY2ROWS_CACHE[sk.key])||[]);"""
    NEW = """    const _listenerApplyFor=(evName, ctx)=>{
      try{
        /* S581 旁路诊断（只在 window.__l2LADbgOn 为真时记录） */
        const _d581=(m)=>{ try{ if(window.__l2LADbgOn) window.__l2LADbg=m; }catch(e){} };
        _d581('enter');
        if(!ctx){ _d581('no-ctx'); return false; }
        const rows=((KEY2ROWS_CACHE[sk.key])||[]);
        _d581('rows='+rows.length);"""

    if OLD not in t:
        print('FAIL: 入口锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 关键分支：matchName 为空、rows 里无 listener_data、通道不匹配、hit 不命中、tgt 空
    OLD2 = """        if(!matchName) return false;
        const cands=[matchName];"""
    NEW2 = """        if(!matchName){ _d581('no-matchName ch='+ch); return false; }
        const cands=[matchName];"""
    if OLD2 in t:
        t = t.replace(OLD2, NEW2, 1)
    else:
        print('WARN: matchName 锚点未找到')

    OLD3 = """          if(!r || !r.listener_data) continue;
          const ld=r.listener_data;"""
    NEW3 = """          if(!r){ _d581('row-null'); continue; }
          if(!r.listener_data){ _d581('no-ld param='+String(r.param||'')); continue; }
          const ld=r.listener_data;"""
    if OLD3 in t:
        t = t.replace(OLD3, NEW3, 1)
    else:
        print('WARN: listener_data 锚点未找到')

    OLD4 = """              const tgt=(r.param? String(r.param) : (r.state_sets && typeof r.state_sets[hit]==='number')
                          ? String(hit) : null);
              if(!tgt) continue;"""
    NEW4 = """              const tgt=(r.param? String(r.param) : (r.state_sets && typeof r.state_sets[hit]==='number')
                          ? String(hit) : null);
              if(!tgt){ _d581('no-tgt hit='+String(hit)); continue; }
              _d581('match param='+String(r.param||'')+' hit='+String(hit)+' val='+String(val));"""
    if OLD4 in t:
        t = t.replace(OLD4, NEW4, 1)
    else:
        print('WARN: tgt 锚点未找到')

    OLD5 = """              try{ if(execL){ execL(tgt, v, (window.__l2PSTATE||30)); n++; } }catch(e){}"""
    NEW5 = """              try{ if(execL){ execL(tgt, v, (window.__l2PSTATE||30)); n++; _d581('put '+tgt+'='+v); }
                   else { _d581('no-execL'); } }catch(e){ _d581('put-fail:'+String(e).slice(0,60)); }"""
    if OLD5 in t:
        t = t.replace(OLD5, NEW5, 1)
    else:
        print('WARN: put 锚点未找到')

    OLD6 = """        if(n) try{ window.__l2ListenerApplied=(window.__l2ListenerApplied||0)+n; }catch(e){}
        return n>0;"""
    NEW6 = """        if(n) try{ window.__l2ListenerApplied=(window.__l2ListenerApplied||0)+n; }catch(e){}
        _d581('done n='+n);
        return n>0;"""
    if OLD6 in t:
        t = t.replace(OLD6, NEW6, 1)
    else:
        print('WARN: done 锚点未找到')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())