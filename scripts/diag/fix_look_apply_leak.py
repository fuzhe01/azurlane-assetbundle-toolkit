#!/usr/bin/env python3
"""§338 修真泄漏：`LOOK_FOLLOW` 匿名监听器 → 具名 + 补 off；并处理死代码。

## 审核实测（身份枚举，用 EventEmitter3 的 listeners()）
```
基线（未挂哨兵）n=2   ['LOOK_FOLLOW', 'PHYS_OVER']
挂哨兵后       n=3   ['LOOK_FOLLOW', 'PHYS_OVER', 'SENTINEL']
切船后旧实例   n=2   ['LOOK_FOLLOW', 'SENTINEL']      ← PHYS_OVER 被正确摘掉
⇒ 去掉哨兵，**残留 = ['LOOK_FOLLOW']** ⇒ 真泄漏
```

## 三处改动
```
① L4972 的匿名内联箭头 → 具名 `_lookApply`，my.off 补 off
   ⚠️ 已核 `im = mdl.internalModel`（L2229）⇒ 同一个对象，off 用 mdl.internalModel 有效
② `_pinT` / `_frz` 的 off 是**死代码**（审核实测）：
   `BASE_PINS={}` 空字面量且全文件无写入 ⇒ _pinT 从不注册
   `_frz` 只在 `?freezehand` 下注册
   ⇒ 改成显式注释说明「不存在」，避免下一个审核者再判一次「以为修好了」
③ 保留 _physOver（已实测被正确摘掉）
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
    if '_lookApply' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # ── ① 视线监听具名 ──
    tgt = None
    for i, l in enumerate(lines):
        if "im.on('beforeModelUpdate', ()=>{" in l:
            tgt = i
            break
    if tgt is None:
        print('✗ 找不到视线匿名监听')
        return 1
    # 找配对结束
    d = 0
    started = False
    end = None
    for k in range(tgt, min(tgt + 40, len(lines))):
        if '{' in lines[k]:
            started = True
        d += lines[k].count('{') - lines[k].count('}')
        if started and d == 0:
            # 该行应是 `});` 或 `}` 结尾
            end = k
            break
    if end is None:
        print('✗ 找不到监听器结束')
        return 1
    print(f'视线监听器: L{tgt+1} ~ L{end+1}')

    # 改注册行：把 `im.on('beforeModelUpdate', (()=>{` 换成具名
    ind = len(lines[tgt]) - len(lines[tgt].lstrip())
    tail = '\r' if lines[tgt].endswith('\r') else ''
    lines[tgt] = (' ' * ind + "const _lookApply=()=>{") + tail
    # 结束行：把 `});` 换成 `};` + 注册
    e_ind = len(lines[end]) - len(lines[end].lstrip())
    e_tail = '\r' if lines[end].endswith('\r') else ''
    lines[end] = (N_join([
        ' ' * e_ind + '};',
        ' ' * e_ind + "/* §338：具名以便 my.off 能摘（原为匿名内联箭头 ⇒ 引用不到 ⇒ 每次换肤多一个泄漏） */",
        ' ' * e_ind + "try{ im.on('beforeModelUpdate', _lookApply); }catch(e){}",
        ' ' * e_ind + "try{ window.__l2LookApplyRef=()=>_lookApply; }catch(e){}",
    ]) + e_tail)

    text2 = '\n'.join(lines)

    # ── ② 死代码说明 ──
    OFF_OLD = ("try{ if(typeof _pinT==='function') mdl.internalModel.off('beforeModelUpdate', _pinT); }catch(e){}")
    if OFF_OLD in text2:
        OFF_NEW = N_join([
            "/* 🔴 2026-11-06（§338）**`_pinT` 的 off 是死代码**（审核实测）",
            "   `BASE_PINS[sk.key]` 恒为 null（`BASE_PINS={}` 空字面量且全文件无写入）",
            "   ⇒ `if(_pins){const _pinT=...}` 从不执行 ⇒ `typeof _pinT` 恒 'undefined'",
            "   ⇒ 这行**永远不会执行**。保留是为了「将来 BASE_PINS 有内容时自动生效」，",
            "      但现在它是死的 ⇒ 留着会让审核者再判一次「以为修好了」。",
            "   判据：若将来给 BASE_PINS 填值，这行会自动生效（不需要再改代码）。 */",
            "try{ if(typeof _pinT==='function') mdl.internalModel.off('beforeModelUpdate', _pinT); }catch(e){}",
        ])
        text2 = text2.replace(OFF_OLD, OFF_NEW, 1)

    OFF2_OLD = ("try{ if(typeof _frz==='function') mdl.internalModel.off('beforeModelUpdate', _frz); }catch(e){}")
    if OFF2_OLD in text2:
        OFF2_NEW = N_join([
            "/* §338：`_frz` 只在 `?freezehand` 诊断开关下注册（`_AB.has('freezehand')`）",
            "   ⇒ 默认不注册 ⇒ 这行默认是死的；但**开了 ?freezehand 就会注册且这行能摘**",
            "   ⇒ 保留（与 _pinT 的区别：_frz 有一个能注册的路径）。 */",
            "try{ if(typeof _frz==='function') mdl.internalModel.off('beforeModelUpdate', _frz); }catch(e){}",
        ])
        text2 = text2.replace(OFF2_OLD, OFF2_NEW, 1)

    # ── ③ my.off 补 _lookApply ──
    OFF3_OLD = ("try{ if(typeof _physOver==='function') mdl.internalModel.off('beforeModelUpdate', _physOver); }catch(e){}")
    if OFF3_OLD in text2:
        OFF3_NEW = N_join([
            "try{ if(typeof _physOver==='function') mdl.internalModel.off('beforeModelUpdate', _physOver); }catch(e){}",
            "      /* §338：视线跟随监听（审核实测残留 = ['LOOK_FOLLOW']）—— 真泄漏，补摘 */",
            "      try{ if(typeof _lookApply==='function') mdl.internalModel.off('beforeModelUpdate', _lookApply); }catch(e){}",
        ])
        text2 = text2.replace(OFF3_OLD, OFF3_NEW, 1)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text2)
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    print(f'   _lookApply: {text2.count("_lookApply")} 处')
    return 0


def N_join(parts):
    return '\r\n'.join(parts)


if __name__ == '__main__':
    sys.exit(main())