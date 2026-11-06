#!/usr/bin/env python3
"""修：把 30s 自动播模块搬到 `renderLive2D` 顶层执行区（不是 onUp 回调内）。

## 根因（本轮实测）
```
我把 `armIdleAutoTimer` + 出口注册放在了 **`onUp` 事件回调内部**（10198-10760 范围）
而 `onUp` 只有 pointerup 才执行 ⇒ **页面加载后出口一直不存在**
现象：`window.__l2ArmIdleAuto` / `__l2IdleAutoState` 均 '(缺)'
```
## 修法
```
① 从 onUp 内剪掉整块（含 mainIdleGroups 也一起搬 —— 它也是纯函数，不依赖 onUp 局部变量）
   ⚠️ 但 mainIdleGroups 引用 `groups`（外层已有）和 `wordsOf`（全局）⇒ 搬到顶层安全
② 插到 `renderLive2D` 里「其它顶层 const 定义之后、ticker 注册之前」的位置
   用 `playVoice` 或 `window.__l2SavePose` 这类确定的顶层语句当锚点
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', newline='').read().split('\n')

    # ── 定位 30s 模块（含注释头）──
    s = None
    for i, l in enumerate(lines):
        if '重建「放置 30 秒自动播' in l:
            s = i
            break
    if s is None:
        print('✗ 找不到模块头')
        return 1
    while s > 0 and '/*' not in lines[s]:
        s -= 1
    e = None
    for k in range(s, min(s + 130, len(lines))):
        if 'window.__l2IdleAutoState=' in lines[k]:
            for kk in range(k, min(k + 6, len(lines))):
                if lines[kk].strip() == '}catch(e){}':
                    e = kk
                    break
            break
    if e is None:
        print('✗ 找不到模块尾')
        return 1
    block = lines[s:e + 1]
    print(f'30s 模块: {s+1} ~ {e+1}（{len(block)} 行）')
    del lines[s:e + 1]

    # ── 定位 mainIdleGroups（也一起搬）──
    mg_s = None
    for i, l in enumerate(lines):
        if '`main_1..N` 候选池' in l:
            mg_s = i
            break
    if mg_s is None:
        print('⊘ mainIdleGroups 注释头找不到，跳过搬它')
        mg_block = []
    else:
        while mg_s > 0 and '/*' not in lines[mg_s]:
            mg_s -= 1
        mg_e = None
        for k in range(mg_s, min(mg_s + 50, len(lines))):
            if lines[k].strip() == '};':
                mg_e = k
                break
        if mg_e is None:
            print('⊘ mainIdleGroups 尾找不到')
            mg_block = []
        else:
            mg_block = lines[mg_s:mg_e + 1]
            print(f'mainIdleGroups: {mg_s+1} ~ {mg_e+1}（{len(mg_block)} 行）')
            del lines[mg_s:mg_e + 1]

    # ── 找 renderLive2D 内的顶层锚点 ──
    # 用 `window.__l2SavePose` 注册那条（它是 renderLive2D 顶层执行的语句）
    anchor = None
    for i, l in enumerate(lines):
        if 'try{ window.__l2SavePose=' in l or 'window.__l2SavePose=' in l:
            anchor = i
            break
    if anchor is None:
        # 退而求其次：找 `window.__l2Rows=` （也是顶层注册）
        for i, l in enumerate(lines):
            if 'window.__l2Rows=' in l:
                anchor = i
                break
    if anchor is None:
        print('✗ 找不到顶层锚点')
        return 1
    print(f'锚点: 第 {anchor+1} 行 | {lines[anchor].strip()[:70]}')

    # 插在锚点之后（顺序：mainIdleGroups 先，30s 后）
    ins = anchor + 1
    lines[ins:ins] = mg_block + block
    print(f'已插入到第 {ins+1} 行起（{len(mg_block)+len(block)} 行）')

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('✅ 完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
