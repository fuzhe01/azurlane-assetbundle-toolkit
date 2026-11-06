#!/usr/bin/env python3
"""§334b 按**行号区间**替换（不用字符串锚点 —— CRLF/缩进差异会失配）。

区间：L9372 ~ L9386（`try{ mdl.internalModel.on('beforeModelUpdate', ()=>{ ... }); }catch(e){}`）
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\n'

REPL = [
    "    /* 🔴 2026-11-06（§334）复写器**具名 + 取 .val + isFinite 守卫** —— 修 §332 的 NaN 静默污染",
    "       ## 缺陷（审核实测确凿三次）",
    "       ```",
    "       §332 原代码：`const want=_last[nm]; core.setParameterValueById(nm, want);`",
    "       `getLast()` 返回的是 **{val:4, prio:40, blend:0}** 对象，不是数字",
    "       vendor 的 setParameterValueByIndex：`maximumValues[ix] < 对象` 恒 false ⇒ 不夹紧",
    "       再把对象赋给 Float32Array ⇒ **NaN，且不抛异常**",
    "       实测（raw Float32Array 读数）：Touch_drag21 = NaN × 6/6；对照 Touch_drag19 = NaN × 0/6",
    "       ⇒ 我把「数值被吃」换成了「NaN 污染」，**更严重**",
    "       ```",
    "       ## 我的验收为什么没拦住（审核指出，我接受）",
    "       ```",
    "       我读的是 commit 之后的 `core.getParameterValueById`",
    "       ⇒ 那时 loadParameters 已把值复回快照 ⇒ 读到的是快照值，**不是渲染真正用的值**",
    "       ⇒ 与审核在 ④-4 上踩的坑是同一个（读回点选错）",
    "       正确验收点：`core.update` 入口，或 raw `core._model.parameters.values[ix]`",
    "       ⚠️ 不能过 JSON.stringify（NaN 会序列化成 null ⇒ 误读成「读不到」）",
    "       ```",
    "       ## 为什么同时要具名",
    "       ```",
    "       原为匿名内联箭头 ⇒ `my.off` 引用不到 ⇒ 每换肤多一个监听泄漏",
    "       （审核实测 beforeModelUpdate 的 names=['anon','anon']，n=2）",
    "       ``` */",
    "    const _physOver=()=>{",
    "      try{",
    "        if(!_physOverNames||!_physOverNames.length) return;",
    "        const _last=(paramExec&&paramExec.getLast)?paramExec.getLast():null;",
    "        if(!_last) return;",
    "        for(const nm of _physOverNames){",
    "          const want=_last[nm];",
    "          if(want===undefined||want===null) continue;",
    "          /* ★ 审核修法：getLast 返回 {val,prio,blend} ⇒ 必须取 .val */",
    "          const v=(typeof want==='object')?want.val:want;",
    "          if(v===undefined||v===null) continue;",
    "          if(!isFinite(v)) continue;        /* 防 NaN/Infinity 再进来 */",
    "          try{ core.setParameterValueById(nm, +v); }catch(e){}",
    "          try{ window.__l2PhysOverWrites=(window.__l2PhysOverWrites||0)+1; }catch(e){}",
    "        }",
    "      }catch(e){ try{ window.__l2PhysOverErr=String(e).slice(0,120); }catch(e2){} }",
    "    };",
    "    try{ mdl.internalModel.on('beforeModelUpdate', _physOver); }catch(e){}",
    "    try{ window.__l2PhysOverRef=()=>_physOver; }catch(e){}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    raw = io.open(P, 'rb').read()
    text = raw.decode('utf-8')
    if '§334' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # 定位区间：从含 `mdl.internalModel.on('beforeModelUpdate', ()=>{` 的行，
    # 向上吃掉 `try{`，到配对 `}catch(e){}`
    si = None
    for i, l in enumerate(lines):
        if "mdl.internalModel.on('beforeModelUpdate', ()=>{" in l:
            si = i - 1 if i > 0 and lines[i - 1].strip() == 'try{' else i
            break
    if si is None:
        print('✗ 找不到复写器起点')
        return 1
    ei = None
    d = 0
    for k in range(si, min(si + 30, len(lines))):
        d += lines[k].count('{') - lines[k].count('}')
        if k > si and d == 0:
            ei = k
            break
    if ei is None:
        print('✗ 找不到复写器终点')
        return 1
    print(f'替换区间: L{si+1} ~ L{ei+1}（{ei-si+1} 行）')
    lines[si:ei + 1] = REPL
    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了（并发改写）')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已修  md5 {before} → {md5(P)}')

    # 顺带补 my.off
    t2 = io.open(P, encoding='utf-8', newline='').read()
    OFF_NEEDLE = "off('beforeModelUpdate', _frz)"
    if '_physOver' in t2 and "off('beforeModelUpdate', _physOver)" not in t2:
        L2 = t2.split('\n')
        for i, l in enumerate(L2):
            if OFF_NEEDLE in l and 'off(' in l:
                L2.insert(i + 1,
                          "      /* §334：复写器已具名 ⇒ 必须解绑（原为匿名内联箭头 ⇒ 引用不到 ⇒ 每次换肤多一个泄漏） */\r")
                L2.insert(i + 2,
                          "      try{ if(typeof _physOver==='function') mdl.internalModel.off('beforeModelUpdate', _physOver); }catch(e){}")
                break
        io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(L2))
        print('  ✅ 已补 my.off 解绑')
    return 0


if __name__ == '__main__':
    sys.exit(main())