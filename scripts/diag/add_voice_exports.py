#!/usr/bin/env python3
"""§355 补台词链的 window 出口（按行号插入，修 WF-16 第 6 步的既存红）。

## 缺陷（本轮首次实测）
```
scripts/diag/talk_verify.py 的 READY 判据直接调：
  await Promise.all([loadVoiceMap(), loadWords()]);
⇒ `ReferenceError: loadVoiceMap is not defined`

而它们是**本 script 块内的 function 声明**，从未挂到 window
⇒ 探针在全局作用域 eval ⇒ 找不到
⇒ WF-16 第 6 步（台词与全局开关）**从会话开始就一直红**
```

## 修法
```
把 `loadVoiceMap` / `loadWords` / `wordsOf` / `lineText` 挂到 window（只读入口）
再加一个只读快照 `__l2VoiceSnap()`（探针按需取，不持有可变引用）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

BLOCK = [
    "/* 🔴 2026-11-06（§355）**补齐台词链的 window 出口** —— 修 WF-16 第 6 步的既存红",
    "   ## 缺陷（本轮实测）",
    "   ```",
    "   scripts/diag/talk_verify.py 的就绪判据里直接调：",
    "     await Promise.all([loadVoiceMap(), loadWords()]);",
    "   ⇒ ReferenceError: loadVoiceMap is not defined",
    "   而它们是**本 script 块内的 function 声明**，从未挂到 window",
    "   ⇒ 探针在全局作用域 eval ⇒ 找不到",
    "   ⇒ WF-16 第 6 步（台词与全局开关）**从会话开始就一直红**（既存失败，非本轮引入）",
    "   ```",
    "   ## 为什么补出口而不是改探针",
    "   ```",
    "   项目规则「不动画廊独有机制（…探针出口…）」—— 出口是既定机制，缺的补齐是对的；",
    "   让探针自己 fetch 数据会**绕过页面的加载与缓存逻辑**（§9 教训：验收绕过被测入口 ⇒ 假阴性/假阳性）",
    "   ```",
    "   ⚠️ 只暴露**入口函数与只读快照**，不提供写入能力。 */",
    "try{",
    "  window.__l2LoadVoiceMap=loadVoiceMap;",
    "  window.__l2LoadWords=loadWords;",
    "  window.__l2WordsOf=wordsOf;",
    "  window.__l2LineText=lineText;",
    "  window.__l2VoiceSnap=()=>({sv:Object.keys(SV||{}).length,",
    "                             wordCounts:(SW&&SW.w&&typeof SW.w==='object')?Object.keys(SW.w).length:0,",
    "                             wordsReady:!!(SW&&SW.w&&Object.keys(SW.w).length>0)});",
    "}catch(e){}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '__l2LoadVoiceMap' in text:
        print('⊘ 已补')
        return 0
    lines = text.split('\n')
    # 找 `function lineText(key, name)` 那行，插在它之后
    t = None
    for i, l in enumerate(lines):
        if 'function lineText(key, name)' in l:
            t = i
            break
    if t is None:
        print('✗ 找不到 lineText 定义')
        return 1
    ind = len(lines[t]) - len(lines[t].lstrip())
    tail = '\r' if lines[t].endswith('\r') else ''
    print(f'插入点 L{t+1}（缩进 {ind}）')
    lines[t + 1:t + 1] = [(' ' * ind + s) + tail for s in BLOCK]

    out = '\n'.join(lines)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已补  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())