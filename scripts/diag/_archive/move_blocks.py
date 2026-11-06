#!/usr/bin/env python3
"""把误插进 `drawAreas()` 里的两块代码搬到正确位置。

## 事故
```
我用 `raw.replace(anchor, POOL + anchor, 1)` 插 `mainIdleGroups`
但那个 anchor `      if(!g){` 在文件里**第一次出现的位置**是
`drawAreas()` 内部的 `if(!g){ tx.visible=false; return; }`（:5909 附近）
⇒ 结果把 pool + 30s 模块都插进了 drawAreas() 里面
⇒ 它们在 drawAreas 被调用时才定义，而 `onUp` 引用它们时**作用域内不存在**
=> 现象：`__l2ArmIdleAuto` / `__l2IdleAutoState` 都缺，空白点 main_N 也不播
```

## 修法
```
① 把这两块从 drawAreas 里**整段剪掉**（恢复 drawAreas 原样）
② 找到 `onUp` 里真正的空白分支（`if(!g){` 且**后面紧跟注释提到 main_N**）
③ 插到那之前
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def find_block(lines, start_marker, end_marker):
    s = None
    for i, l in enumerate(lines):
        if start_marker in l:
            s = i
            break
    if s is None:
        return None, None
    for k in range(s, min(s + 400, len(lines))):
        if end_marker in lines[k]:
            return s, k
    return s, None


def main():
    raw = io.open(P, encoding='utf-8', newline='').read()
    lines = raw.split('\n')

    # ── ① 剪掉 drawAreas 里的两块 ──
    # 块 A: mainIdleGroups 注释块 + 函数（从「`main_1..N` 候选池」注释开始到 `      };`）
    a_s = None
    for i, l in enumerate(lines):
        if '`main_1..N` 候选池' in l:
            a_s = i
            break
    if a_s is None:
        print('⊘ 找不到块 A（mainIdleGroups）')
        a_e = None
    else:
        # 向上吃掉注释开头 `/* ═══`
        j = a_s
        while j > 0 and '/*' not in lines[j]:
            j -= 1
        a_s = j
        a_e = None
        for k in range(a_s, min(a_s + 60, len(lines))):
            if lines[k].strip() == '};':
                a_e = k
                break
    print(f'块 A（mainIdleGroups）: {a_s+1 if a_s is not None else None} ~ {a_e+1 if a_e else None}')

    # 块 B: 30s 模块（从「重建「放置 30 秒自动播」」注释到 `    }catch(e){}`）
    b_s = None
    for i, l in enumerate(lines):
        if '重建「放置 30 秒自动播' in l:
            b_s = i
            break
    b_e = None
    if b_s is not None:
        for k in range(b_s, min(b_s + 90, len(lines))):
            if 'window.__l2ArmIdleAuto=armIdleAutoTimer' in lines[k]:
                # 再往后找到 `    }catch(e){}` 结束
                for kk in range(k, min(k + 5, len(lines))):
                    if lines[kk].strip() == '}catch(e){}':
                        b_e = kk
                        break
                break
    print(f'块 B（30s 模块）: {b_s+1 if b_s is not None else None} ~ {b_e+1 if b_e else None}')

    if a_e is None or b_e is None:
        print('✗ 边界识别失败，不动')
        return 1

    # 按行号从后往前删（避免位移）
    spans = []
    if a_s is not None and a_e is not None:
        spans.append((a_s, a_e))
    if b_s is not None and b_e is not None:
        spans.append((b_s, b_e))
    spans.sort(reverse=True)
    saved = []
    for s, e in spans:
        saved.append(lines[s:e + 1])
        del lines[s:e + 1]
    print(f'已剪掉 {len(spans)} 块')

    # ── ② 找真正的空白分支（onUp 里） ──
    raw2 = '\n'.join(lines)
    # 特征：注释里提到 main_N 的 if(!g){
    cands = []
    for i, l in enumerate(lines):
        if 'if(!g){' in l:
            ctx = '\n'.join(lines[i:i + 6])
            if 'main_N' in ctx or '空白' in ctx:
                cands.append(i)
    print(f'找到 {len(cands)} 个候选空白分支: {[c+1 for c in cands]}')

    if not cands:
        print('✗ 找不到真正的空白分支，需手工定位')
        io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
        return 1

    ins = cands[0]
    # 插在它之前（按原顺序：pool 在前，30s 在后）
    for blk in reversed(saved):
        lines[ins:ins] = blk
    print(f'已插入到第 {ins+1} 行之前')

    io.open(P, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    print('✅ 完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())
