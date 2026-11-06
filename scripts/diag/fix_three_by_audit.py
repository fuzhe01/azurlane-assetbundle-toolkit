#!/usr/bin/env python3
"""§330 按审核报告一次修三处（每处都有一行改法 + 真源依据）。

## 要修的三处
```
A) `||mdl` 兜底 × 3 处（L2104 / L2115 / L2162，另 L2019 同型）
   审核：`mdl` 的三处声明（L1595 / L2186 / L12070）**全部不在回调体祖先链上**
        ⇒ `||mdl` 的右半边**必然抛 ReferenceError**，被 catch 吞
        ⇒ 主路径 __l2ModelRef() 返回 null 的时刻（换肤中/模型重建窗口）
           → `_cmm` 保持 null → cur='' → action 门失效 → 空 pool → why=emptypool
   修：删掉 `||mdl`

B) `_pinT` / `_frz` 没有对应的 off（L9316 / L9333 只有 on）
   审核：`internalModel.destroy` 只 emit('destroy') **不摘监听器**
        ⇒ 每换一次皮肤多 2 个泄漏监听
        ⇒ 且它们每帧读 `mm`（旧闭包）⇒ 指向已销毁对象 ⇒ 每帧抛错被吞
   修：`my.off` 里补两行；`_pinT` 在 `if(_pins)` 内定义（可能不存在）⇒ 必须 try 包

C) 删 `play()` 里的 `armIdleAutoTimer()`（L4082）
   审核：真源 `TriggerNextEventAuto()` 的 5 个调用点
        （mainbasepainting.lua :208 / :224 / :347 / :506 / :567 / :55）
        **没有一处对应「每次 play()」**
        `TriggerEvent` 里的 `RemoveTimer()` 是**删**不是**排**
        ⇒ 我加的 L4082 会让每次点击把 30s 从头数 ⇒ 频繁交互时**永不自动播**
   修：删掉 L4082 那一处，保留：
        · L3092（_fallbackOnce 尾部 = OnDisplayWordEnd 的等价物）✅
        · L11160（空白点击 = TriggerEvent）✅
```
"""
import hashlib
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    steps = []

    # ── A) 删 ||mdl（4 处，必须带缩进区分，否则 `const _m=` 会撞）──
    #  A1 / A4 共用 `const _m=`，靠缩进区分：A1 = 12 空格，A4 = 33 空格
    A1 = "            const _m=(window.__l2ModelRef?window.__l2ModelRef():null)||mdl;"
    A1N = ("            /* §330：删 `||mdl` 兜底 —— `mdl` 三处声明全不在回调体祖先链上，"
           "右半边必然抛 ReferenceError 被 catch 吞 */\r\n"
           "            const _m=(window.__l2ModelRef?window.__l2ModelRef():null);")
    steps.append(('A1 L2019', A1, A1N, 1))

    A2 = "let _cmm=null; try{ _cmm=(window.__l2ModelRef?window.__l2ModelRef():null)||mdl; }catch(e){}"
    A2N = ("let _cmm=null; try{ _cmm=(window.__l2ModelRef?window.__l2ModelRef():null); "
           "}catch(e){}   /* §330：删 ||mdl */")
    steps.append(('A2 L2104', A2, A2N, 1))

    A3 = "                const _m2=(window.__l2ModelRef?window.__l2ModelRef():null)||mdl;"
    A3N = "                const _m2=(window.__l2ModelRef?window.__l2ModelRef():null);   /* §330：删 ||mdl */"
    steps.append(('A3 L2115', A3, A3N, 1))

    A4 = "        cur:(()=>{ try{ const _m=(window.__l2ModelRef?window.__l2ModelRef():null)||mdl;"
    A4N = "        cur:(()=>{ try{ const _m=(window.__l2ModelRef?window.__l2ModelRef():null);   /* §330 */"
    steps.append(('A4 L2162', A4, A4N, 1))

    # ── B) my.off 补 _pinT / _frz ──
    B_OLD = "try{mdl.internalModel.off('afterMotionUpdate', stateApply);}catch(e){}"
    B_NEW = (N.join([
        "      /* 🔴 2026-11-06（§330）补 `_pinT` / `_frz` 的解绑",
        "         ## 为什么（审核实测的身份级证据）",
        "         ```",
        "         `internalModel.destroy` 只 emit('destroy')，**不摘监听器**",
        "         ⇒ 每换一次皮肤多 2 个泄漏监听（_pinT / _frz 都挂 beforeModelUpdate）",
        "         ⇒ 且它们每帧读闭包里的 `mm` ⇒ 指向已销毁对象 ⇒ 每帧抛错被 catch 吞",
        "         ```",
        "         ## 判据（审核给的，别用「新实例监听器数=1」）",
        "         ```",
        "         那个判据**天然通过**（每次换肤都重建 internalModel，新实例恒为 1）",
        "         正确做法：切换前存档旧实例 + 挂独立命名哨兵",
        "                   切换后回数**旧实例**并做身份枚举",
        "                   afterMotionUpdate 数组 == [SENTINEL]",
        "                   阳性对照：同实例 beforeModelUpdate 必须仍残留",
        "         ```",
        "         ⚠️ `_pinT` 定义在 `if(_pins){...}` 内（BASE_PINS[sk.key] 为空时不存在）",
        "            ⇒ 必须 `typeof` 判存，不能直接引用 */",
        "      try{ if(typeof _pinT==='function') mdl.internalModel.off('beforeModelUpdate', _pinT); }catch(e){}",
        "      try{ if(typeof _frz==='function') mdl.internalModel.off('beforeModelUpdate', _frz); }catch(e){}",
        "      try{mdl.internalModel.off('afterMotionUpdate', stateApply);}catch(e){}",
    ]))
    steps.append(('B off _pinT/_frz', B_OLD, B_NEW, 1))

    # ── C) 删 play() 里的重排（L4080-4083，按实际缩进）──
    C_OLD = N.join([
        "        /* §324：`play()` 成功后重排 30s（真源 `mainbasepainting.lua:241`",
        "         TriggerEvent 内 RemoveTimer 后重排 ⇒ 「每次交互后重排」是真源语义） */",
        "      try{ armIdleAutoTimer(); }catch(e){}",
        "      return true; }catch(e){ return false; } };",
    ])
    C_NEW = N.join([
        "        /* 🔴 2026-11-06（§330）**删掉 §324 在 play() 里的重排** —— 审核指出它是错的",
        "           ## 真源 `TriggerNextEventAuto()` 的调用点（mainbasepainting.lua）",
        "           ```",
        "           :208 / :224  EnableOrDisableMove 的两条分支",
        "           :347        OnDisplayWordEnd（一条台词播完）",
        "           :506        PlayCV 的 else 分支（无 CV 时才排）",
        "           :567        _Resume",
        "           :55         Load 完成",
        "           ```",
        "           **没有一处对应「每次 play()」**；`TriggerEvent` 里的 `RemoveTimer()` 是**删**不是**排**",
        "           ## 为什么必须删",
        "           ```",
        "           保留它会让「每点一次动作，30s 就从头数」⇒ 频繁交互时**永不自动播**",
        "           ```",
        "           ## 30s 重排点只保留两处（与真源对齐）",
        "           ```",
        "           · `_fallbackOnce` 尾部 = OnDisplayWordEnd 等价物（:347）  ← L3091-3092",
        "           · 空白点击分支         = TriggerEvent（交互一次后重排）    ← L11160",
        "           ``` */",
        "      return true; }catch(e){ return false; } };",
    ])
    steps.append(('C 删 play 重排', C_OLD, C_NEW, 1))

    for name, old, new, want in steps:
        n = text.count(old)
        if n != want:
            print(f'✗ {name}: 期望 {want} 次，实际 {n} 次（中止，未写盘）')
            return 1

    for name, old, new, want in steps:
        text = text.replace(old, new, 1)
        print(f'  ✅ {name}')

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 全部应用  md5 {before} → {md5(P)}')
    print(f'   ||mdl 残留: {text.count("||mdl")}')
    print(f'   armIdleAutoTimer() 调用: {text.count("armIdleAutoTimer();")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())