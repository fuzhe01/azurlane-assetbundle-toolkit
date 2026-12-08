"""第5条 - 21【决定性】：SIREN 的 carry 机制 vs 画廊的等价实现。

## 已查明
SIREN `runtime.js:32`:
```js
this.carryPids = new Set(Object.values(clips).flatMap(c => Object.keys(c.carry ?? {})));
this.preservePids = new Set([...this.statePids, ...this.carryPids]);
```
`preservePids` = **复位豁免全集** ⇒ `beginSmoothReset` 不碰这些参数。

`idle1` 的 carry（91 项）里含：
```js
Param68:  [7, 7]        电视雪花
Param200: [1, 0.893]    电视闪光
Param20:  [27, 27]      电视层级
Param39:  [30, 30]      电视透视
Param53:  [15, 5]       电视雪花
```
⇒ **SIREN 在 idle1 播放期间把这些电视参数「携带」住，不让复位逻辑写回默认值。**

画廊侧 `motion_curve_sets[KEY]` 只有**参数名数组**，丢了首尾值 ⇒ 无法重建 carry。

## 本脚本判据
1. 画廊的豁免集 `_l2PidsOf()` 里有没有 Param68/200/20/39/53？
2. 若没有 ⇒ 这些参数每帧被 `_writeDefaults` 写回默认值 ⇒ 电视画面永远停在默认 ⇒
   **这就是「画廊缺什么」的确切答案**
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')
src = io.open(HTML, encoding='utf-8').read()

WATCH = ['Param68', 'Param200', 'Param20', 'Param39', 'Param53',
         'touch_drag27', 'touch_drag26']

print('=== 1. 画廊 `_l2PidsOf` 实现（豁免集来源）===')
m = re.search(r'function\s+_l2PidsOf\s*\([^)]*\)\s*\{', src)
if m:
    # 取函数体（括号配平）
    i = m.end() - 1
    depth = 0
    while i < len(src):
        if src[i] == '{':
            depth += 1
        elif src[i] == '}':
            depth -= 1
            if depth == 0:
                break
        i += 1
    body = src[m.start():i + 1]
    print(body[:2000])
else:
    print('  未找到 _l2PidsOf')

print()
print('=== 2. 页面里有没有 carry / preservePids 概念 ===')
for kw in ('carryPids', 'preservePids', 'carry', 'preserveIdx',
           'beginSmoothReset', 'statePids'):
    n = len(re.findall(re.escape(kw), src))
    print(f'  {kw:20s} 出现 {n} 次')

print()
print('=== 3. WATCH 里哪些参数在页面有特殊处理 ===')
for w in WATCH:
    # 找 w 出现的位置
    occ = [m.start() for m in re.finditer(re.escape(w), src)]
    print(f'  {w:14s} 页面出现 {len(occ)} 次')