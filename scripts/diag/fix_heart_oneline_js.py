#!/usr/bin/env python3
"""§394 修 §393 的回归：多行三引号 ev 在 CRLF 文件里会把 CR 带进 JS ⇒ 表达式无效。

## 缺陷（本轮实测）
```
§393 我把等待块写成多行 Python 三引号 ev(...)
⇒ 文件是 CRLF ⇒ 三引号内的换行变成 CRLF ⇒ **JS 表达式里混入回车**
⇒ ev() 返回 **None**（表达式无效，没有 exceptionDetails，也没有 value）
⇒ 实测输出：`实际回待机组: cur= prio=None v=None constWins=None`
   ⇒ cur 是空串、其余全 None ⇒ 一次循环都没拿到数据
```

## 判据（同一份代码单行写法的对照）
```
单行 ev("(()=>{...})()", 25)      ⇒ 正常
多行三引号 + CRLF                 ⇒ 返回 None
```

## 修法
```
把 JS 表达式写成**单行**（用 ; 分隔）
⇒ 本项目其它探针全部用单行写法，这里对齐
```

## 缺陷（本轮实测）
```
§393 我把等待块写成多行 Python 三引号：
    st = ev("""(()=>{try{
      ...
    }catch(e){return 'ERR';}})()""", 25)
⇒ 文件是 CRLF ⇒ 三引号内的换行变成 `\\r\\n` ⇒ **JS 表达式里混入回车**
⇒ `ev()` 返回 **None**（表达式无效，没有 exceptionDetails，也没有 value）
⇒ 实测输出：`实际回待机组: cur= prio=None v=None constWins=None`
   ⇒ cur 是空串、其余全 None ⇒ 一次循环都没拿到数据
```

## 判据（同一份代码单行写法的对照）
```
单行：ev("(()=>{...})()", 25)      ⇒ 正常
多行三引号 + CRLF                 ⇒ 返回 None
```

## 修法
```
把 JS 表达式写成**单行**（用 `;` 分隔），或显式 `.replace('\r','')` 清洗
⇒ 本项目已有先例：其它探针都用单行 `ev(...)` 写法
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'

# 把多行 JS 换成单行（用 ; 分隔）
OLD = '''        st = ev("""(()=>{try{
          const m=window.__l2ModelRef(); const mm=m.internalModel.motionManager;
          const s2=mm.state||{};
          const c=m.internalModel.coreModel;
          const ix=c.getParameterIndex('ButtHeart1');
          const raw=c._model.parameters.values;
          return JSON.stringify({cur:String(s2.currentGroup||''),
            playing:!!s2.playing, prio:s2.currentPriority,
            v:(ix>=0)?+raw[ix].toFixed(4):null,
            cw:window.__l2PinsConstWins||0});
        }catch(e){return 'ERR';}})""", 25)'''

NEW = '''        # 🔴 2026-11-07（§394）**JS 必须单行** —— 多行三引号在 CRLF 文件里会把 `\\r`
        #    带进表达式 ⇒ `ev()` 返回 None（实测：`cur= prio=None v=None`）
        #    本项目其它探针全部用单行写法，这里对齐
        _JS_WAIT = ("(()=>{try{"
                    "var m=window.__l2ModelRef();var mm=m.internalModel.motionManager;"
                    "var s2=mm.state||{};var c=m.internalModel.coreModel;"
                    "var ix=c.getParameterIndex('ButtHeart1');"
                    "var raw=c._model.parameters.values;"
                    "return JSON.stringify({cur:String(s2.currentGroup||''),"
                    "playing:!!s2.playing,prio:s2.currentPriority,"
                    "v:(ix>=0)?+raw[ix].toFixed(4):null,"
                    "cw:window.__l2PinsConstWins||0});"
                    "}catch(e){return 'ERR';}})()")
        st = ev(_JS_WAIT, 25)'''

OLD2 = '''        settled = d
        print(f'  ⚠️ 20 秒内未达稳定判据 ⇒ 取当前值 v={v} cur={cur}')'''
NEW2 = '''        settled = dict(d or {})
        print(f'  ⚠️ 20 秒内未达稳定判据 ⇒ 取当前值 {settled}')'''

OLD3 = '''            settled = d
                    break'''
NEW3 = '''            settled = dict(d)
                    break'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_JS_WAIT' in text:
        print('⊘ 已修')
        return 0
    n = 0
    nl = '\r\n' if '\r\n' in text else '\n'
    tmp = text.replace('\r\n', '\n')
    if OLD in tmp:
        tmp = tmp.replace(OLD, NEW, 1)
        n += 1
        print('✅ 已改单行 JS')
    else:
        print('✗ 锚点1（多行 JS）未匹配')
    if OLD2 in tmp:
        tmp = tmp.replace(OLD2, NEW2, 1)
        n += 1
        print('✅ 已改超时分支护')
    if OLD3 in tmp:
        tmp = tmp.replace(OLD3, NEW3, 1)
        n += 1
        print('✅ 已改 settled 赋值')
    if n == 0:
        return 1
    out = tmp.replace('\n', nl)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 共改 {n} 处  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())