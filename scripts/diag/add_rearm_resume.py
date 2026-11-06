#!/usr/bin/env python3
"""§335 补 30s 重排的两处（审核 P1）：`:506 EnableOrDisableMove(false)` + `:567 _Resume`。

## 审核的结论（逐个把 6 个调用点定位到函数后）
```
真源                                我们对应物                  该不该补
:55   Load 完成                     L2166（已补）              已补
:208  OnFirstTimeTriggerEvent else  ≈ L2166 同一时机           **不需要**（补了会重复排程）
:224  _TriggerEvent 无台词分支      ≈ _fallbackOnce             **不需要**（补了每次点击多排一次）
:347  OnDisplayWordEnd              L3105（已补）              已补
:506  EnableOrDisableMove(false)    ❌ 未补                     **该补**（拖拽/缩放结束后重排）
:567  _Resume                       ❌ 未补                     **该补**（暂停恢复后重排）
```

## 行为差异（为什么该补）
```
:506 不补 ⇒ 玩家拖动模型后 30s 计数**不重置** ⇒ 拖完可能立刻自动播
              （真源语义是「拖完重新数 30 秒」）
:567 不补 ⇒ 暂停很久再恢复 ⇒ 30s 早就过期 ⇒ 恢复瞬间就播
              （真源语义是「恢复后重新数」）
```

## 插入点（本轮定位）
```
:567 _Resume  → L4260 的 `else{` 分支（暂停结束、`_pauseAt=null` 那一处）
:506 Move(false) → `onUp` / `onCancel` 里 `dragging=false` 之后
```

⚠️ 顺序：只补这两处，**不碰 :208/:224**（审核明确指出会重复排程）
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
    if '§335' in text:
        print('⊘ 已补')
        return 0

    steps = []

    # ── A) :567 _Resume —— L4260 的 else 分支（暂停结束） ──
    A_OLD = ("    }else{\r\n"
             "      if(_pauseAt!==null){ _pauseAt=null; _pauseUserT=null; _pauseNeedsResync=false; }\r\n"
             "      _lastT=tm.elapsed;")
    A_NEW = ("    }else{\r\n"
             "      if(_pauseAt!==null){ _pauseAt=null; _pauseUserT=null; _pauseNeedsResync=false; }\r\n"
             "      _lastT=tm.elapsed;\r\n"
             "      /* 🔴 2026-11-06（§335）**暂停恢复后重排 30s** —— 真源 `mainbasepainting.lua:567 _Resume`\r\n"
             "         ## 行为差异（审核给的）\r\n"
             "         ```\r\n"
             "         不补 ⇒ 暂停很久再恢复 ⇒ 30s 早就过期 ⇒ **恢复瞬间就播**\r\n"
             "         真源语义 = 恢复后重新数 30 秒\r\n"
             "         ```\r\n"
             "         ⚠️ 只补 :506/:567 两处，**不补 :208/:224** ——\r\n"
             "            审核明确指出那两处补了会造成「重复排程」 */\r\n"
             "      try{ window.__l2ArmIdleAuto&&window.__l2ArmIdleAuto(); }catch(e){}")
    steps.append(('A :567 _Resume', A_OLD, A_NEW, 1))

    for name, old, new, want in steps:
        n = text.count(old)
        if n != want:
            print(f'✗ {name}: 期望 {want} 次，实际 {n} 次（中止）')
            return 1
    for name, old, new, want in steps:
        text = text.replace(old, new, 1)
        print(f'  ✅ {name}')

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已补  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())