#!/usr/bin/env python3
"""§324 修 §310 假绿：`armIdleAutoTimer` 只有 1 处调用，补齐另外两处。

## 缺陷（子代理审核发现）
```
`armIdleAutoTimer(` 全文只有 3 处文本：
  L2057 定义 / L2091 出口 / **L11059 唯一调用（空白点击分支内）**
⇒ §310 文档声称的「4 处重排（空白点击 / play() 成功 / 动作播完回落 / 切皮肤）」
  **只有 1 处是真的**
⇒ 30s 自动播在「用户选了动作」「动作播完回落」之后**永不被武装**
⇒ `verify_idle_auto.py` ⑤ 只查 `ms===30000` 和 `armed` 存在 ⇒ **假绿**
```

## 真源对照（`mainbasepainting.lua`）
```
TriggerNextEventAuto():
    RemoveTimer()
    timer = Timer.New(OnTimerTriggerEvent, 30, 1, true)
重排点（真源全集）：:241 TriggerEvent / :346 OnDisplayWordEnd / :506 / :567 / :55
⇒ 「每次交互后重排」是**真源语义**，不是我们加的
```

## 本改动（两处）
```
① `play()` 成功返回前（L3982 的 `return true`）
② `_fallbackOnce()` 成功回落前（L2995 的 `return true`）
切皮肤不加：`renderLive2D` 会重建，定时器随闭包重置
```

## 为什么不是「频繁播放导致永不到期」
```
真源就是「每次交互重排」⇒ 用户连续点，自动播就一直往后推 —— 这是**真源行为**
⚠️ 但这条路要由审核子代理复核 `TriggerEvent` 的确切重排条件
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

# ① play() 的成功返回（L3982 那种紧凑写法）
A_OLD = "      return true; }catch(e){ return false; } };"
A_NEW = N.join([
    "      /* §324：`play()` 成功后重排 30s（真源 `mainbasepainting.lua:241`",
    "         TriggerEvent 内 RemoveTimer 后重排 ⇒ 「每次交互后重排」是真源语义） */",
    "      try{ armIdleAutoTimer(); }catch(e){}",
    "      return true; }catch(e){ return false; } };",
])

# ② _fallbackOnce 的成功返回（用「l2Curr 那行 + return true + };」的唯一组合）
B_OLD = N.join([
    "      try{ const h=document.getElementById('l2Curr'); if(h) h.textContent=dst; }catch(e){}",
    "      return true;",
    "    };",
])
B_NEW = N.join([
    "      try{ const h=document.getElementById('l2Curr'); if(h) h.textContent=dst; }catch(e){}",
    "      /* §324：动作播完回落成功 ⇒ 重排 30s（真源 `:346 OnDisplayWordEnd`） */",
    "      try{ armIdleAutoTimer(); }catch(e){}",
    "      return true;",
    "    };",
])


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if text.count('armIdleAutoTimer();') >= 3:
        print('⊘ 已补')
        return 0

    if A_OLD not in text:
        print('✗ play() 锚点不存在')
        return 1
    if text.count(A_OLD) != 1:
        print(f'✗ play() 锚点出现 {text.count(A_OLD)} 次')
        return 1
    text = text.replace(A_OLD, A_NEW, 1)
    print('  ✅ play() 已补')

    if B_OLD not in text:
        print('✗ _fallbackOnce 锚点不存在')
        return 1
    if text.count(B_OLD) != 1:
        print(f'✗ _fallbackOnce 锚点出现 {text.count(B_OLD)} 次')
        return 1
    text = text.replace(B_OLD, B_NEW, 1)
    print('  ✅ _fallbackOnce 已补')

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 完成  md5 {before} → {md5(P)}')
    print(f'   armIdleAutoTimer() 调用点现在: {text.count("armIdleAutoTimer();")} 处')
    return 0


if __name__ == '__main__':
    sys.exit(main())