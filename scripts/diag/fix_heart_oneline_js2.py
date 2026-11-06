#!/usr/bin/env python3
"""§394 按**行号**把多行 JS 改成单行（CRLF 会把 \\r 带进表达式 ⇒ ev() 返回 None）。

## 缺陷（本轮实测）
```
§393 我写成多行 Python 三引号：
    st = ev("""(()=>{try{
        ...
    }catch(e){return 'ERR';}})()""", 25)
⇒ 文件是 CRLF ⇒ 三引号内的换行变成 CRLF ⇒ JS 表达式里混入回车
⇒ ev() 返回 **None**（表达式无效，既无 exceptionDetails 也无 value）
⇒ 实测：`实际回待机组: cur= prio=None v=None constWins=None` ⇒ 一次数据都没拿到
```

## 判据
```
单行 ev("(...)", 25)      ⇒ 正常
多行三引号 + CRLF         ⇒ 返回 None
⇒ 本项目其它探针全部单行，这里对齐
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'

JS_LINES = [
    "        # 🔴 2026-11-07（§394）**JS 必须单行** —— 多行三引号在 CRLF 文件里会把 CR",
    "        #    带进表达式 ⇒ `ev()` 返回 None（实测：`cur= prio=None v=None`）",
    "        _JS_WAIT = (\"(()=>{try{\"",
    "                    \"var m=window.__l2ModelRef();var mm=m.internalModel.motionManager;\"",
    "                    \"var s2=mm.state||{};var c=m.internalModel.coreModel;\"",
    "                    \"var ix=c.getParameterIndex('ButtHeart1');\"",
    "                    \"var raw=c._model.parameters.values;\"",
    "                    \"return JSON.stringify({cur:String(s2.currentGroup||''),\"",
    "                    \"playing:!!s2.playing,prio:s2.currentPriority,\"",
    "                    \"v:(ix>=0)?+raw[ix].toFixed(4):null,\"",
    "                    \"cw:window.__l2PinsConstWins||0});\"",
    "                    \"}catch(e){return 'ERR';}})()\")",
    "        st = ev(_JS_WAIT, 25)",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_JS_WAIT' in text:
        print('⊘ 已修')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = ei = None
    for i, l in enumerate(lines):
        if l.strip().startswith('st = ev("""(()=>{try{'):
            si = i
            break
    if si is None:
        print('✗ 找不到多行 JS 起点')
        return 1
    for k in range(si, min(si + 14, len(lines))):
        if '}})""", 25)' in lines[k]:
            ei = k
            break
    if ei is None:
        print('✗ 找不到多行 JS 终点')
        return 1
    print(f'替换 L{si+1}~L{ei+1}（{ei-si+1} 行）→ 单行写法')
    lines[si:ei + 1] = JS_LINES

    # 超时分支的 settled 赋值也要护住（d 可能是空 dict）
    for i, l in enumerate(lines):
        if l.strip().startswith('settled = d') and 'dict' not in l:
            lines[i] = l.replace('settled = d', 'settled = dict(d or {})')
            print('✅ 已护住 settled 赋值')

    out = nl.join(lines)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())