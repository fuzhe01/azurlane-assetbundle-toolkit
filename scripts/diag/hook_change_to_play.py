#!/usr/bin/env python3
"""S561 把 `_applyListenerChange` 挂到 `play()` 的入口（真源时机：动作开始那刻）。

## 真源时机
```
`onListenerEvent` 由**事件总线**在动作开始那一刻调用
（`live2ddrag.lua:122` 的 `onListenerTrigger` 就在第一句）
⇒ 我们的 `play(g)` 就是「开始播动作 g」的唯一入口
⇒ 挂在该函数体**第一行**（在 pickAction 之后、组存在性检查之前）
   ⇒ 理由：真源不看 clip 是否存在，只看事件名匹配
   ⇒ 所以即便 clip 不存在（会回落 main_3），change 仍应按**原动作名**匹配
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
    if 'S561' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    OLD = """    const play=(g,pr)=>{
      /* ① 数组 ⇒ 随机取一格（真源 `fillterAction` 等价） */
      g=pickAction(g);
      if(!g) return false;"""
    NEW = """    const play=(g,pr)=>{
      /* ① 数组 ⇒ 随机取一格（真源 `fillterAction` 等价） */
      g=pickAction(g);
      if(!g) return false;
      /* ═══ 🔴 S561 在「开始播动作 g」这一刻应用 listener_data.change ═══
         ## 真源时机
         ```
         `onListenerEvent` 由事件总线在**动作开始那刻**调用
         （live2ddrag.lua:122 的 `onListenerTrigger` 就在第一句）
         ⇒ 本函数是「开始播动作 g」的唯一入口 ⇒ 挂在这里
         ⇒ 且必须在**组存在性检查之前**：真源只看事件名是否匹配，
            不看 clip 是否存在（不存在的 main_* 会回落 main_3，
            但 change 仍应按**原动作名**匹配）
         ```
         ## 为什么挂这里而不是别处
         ```
         产品原来把 change/state_sets 的执行层整块**注释掉了**
         （listener_data 0 处非注释引用）⇒ 这条路径**从未执行过**
         ⇒ eval 的 17 条 PASS 是假通过（靠 captureActionState 跨动作保留）
         ``` */
      try{ if(typeof _applyListenerChange==='function') _applyListenerChange(g); }catch(e){}"""

    t = text.replace('\r\n', '\n')
    if OLD not in t:
        print('FAIL: play() anchor not found')
        return 1
    t = t.replace(OLD, NEW, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())