#!/usr/bin/env python3
"""§328 修 30s 回调的最后一个闭包引用：`play` → `window.__l2play`。

## 完整修复链（每次跑 34 秒才发现下一个）
```
§326  pool: []                    → 读 definitions 而非 groups       ✅
§327  mm is not defined           → 现取 __l2ModelRef()             ✅
§327  idleSet is not defined      → 现建 /^idle\d*$/ 集合            ✅
§328  play is not defined         → 用 window.__l2play 出口          ← 本条
```

## 为什么这些变量都不可达
```
`armIdleAutoTimer` 定义在 L~2057
`mm`(L2226) / `idleSet`(L2274) / `play`(L3643) **都在它后面**
⇒ 30 秒后执行时它们理应已初始化，但实测全部 ReferenceError
⇒ 说明该回调所在的闭包**捕捉不到** `renderLive2D` 主体里的这些 `const`
  （本项目第 N 次踩；§290 的结论：**一律用 window 出口，不依赖闭包**）
```

## 修法
```
`if(play(h))` → `if(typeof window.__l2play==='function' && window.__l2play(h))`
⚠️ 出口缺失时记 why='no-play-exit'（不能静默不播）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD = ("            lastChatEvent=h;\r\n"
       "            if(play(h)){")

NEW = ("            /* §328：`play` 闭包不可达（实测 ReferenceError: play is not defined）⇒ 用 window 出口。\r\n"
       "               本项目已第 N 次踩：`armIdleAutoTimer`(L~2057) 捕捉不到 L3643 的 `const play`。 */\r\n"
       "            lastChatEvent=h;\r\n"
       "            const _playFn=(typeof window.__l2play==='function')?window.__l2play:null;\r\n"
       "            if(!_playFn){ try{ window.__l2IdleAutoWhy='no-play-exit'; }catch(e){} }\r\n"
       "            if(_playFn && _playFn(h)){")


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_playFn' in text:
        print('⊘ 已修')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    n = text.count(OLD)
    if n != 1:
        print(f'✗ 锚点出现 {n} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())