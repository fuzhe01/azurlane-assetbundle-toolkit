#!/usr/bin/env python3
"""S585 删除我新加的 `_applyListenerChange`（原实现已修好，避免双写）。

## 依据
```
① 原实现 `_listenerApplyFor` 存在且完整（3 通道全支持）
② 它的两个真缺陷已修：
   · `execL` 被当函数调用 ⇒ TypeError ⇒ 改用 __l2ParamExecPut（S583）
   · `mode===1` 基准取渲染值 ⇒ 改用目标值（S584）
③ 修后实测：cur=0 val=1 => v=1 / put dxbz4=1 / done n=1 / ret=true ✅
⇒ 我的 `_applyListenerChange` 是**重复实现**，且只支持通道 1
  ⇒ 必须删除，否则同一行会被写两次
```

## 删除范围
```
· L2719 附近的 `const _applyListenerChange=...` 定义块（含 S560 注释）
· L2826 的 `try{ window.__l2ApplyListenerChange=... }catch(e){}`
· L4156 的 `try{ if(typeof _applyListenerChange==='function') _applyListenerChange(g); }catch(e){}`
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
    if 'S585-REMOVED' in text:
        print('already removed')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 找 S560 注释块起点 → 定义块终点（`};` + 导出 try）
    st = None
    for i, l in enumerate(lines):
        if '🔴 S560 实现 `listener_data.change`' in l:
            k = i
            while k > 0 and '/*' not in lines[k]:
                k -= 1
            # 再往上跳过一个空行
            while k > 0 and lines[k - 1].strip() == '':
                k -= 1
            st = k
            break
    if st is None:
        print('FAIL: 找不到 S560 注释块')
        return 1

    en = None
    for i in range(st, len(lines)):
        if 'window.__l2ApplyListenerChange=_applyListenerChange' in lines[i]:
            en = i
            break
    if en is None:
        print('FAIL: 找不到导出语句')
        return 1
    print('S560 定义块: L%d .. L%d（%d 行）' % (st + 1, en + 1, en - st + 1))

    # 标记替换
    lines[st:en + 1] = ['    /* S585-REMOVED：`_applyListenerChange` 已删除',
                        '       ## 删除理由',
                        '       ```',
                        '       原实现 `_listenerApplyFor`（L2889）本来就存在且完整（3 通道全支持）。',
                        '       它的两处真缺陷已修好：',
                        '         · `execL` 被当函数调用 ⇒ TypeError ⇒ 改用 __l2ParamExecPut（S583）',
                        '         · `mode===1` 基准取渲染值 ⇒ 改用目标值（S584 修正）',
                        '       修后实测：cur=0 val=1 => v=1 / put dxbz4=1 / done n=1 / ret=true ✅',
                        '       ⇒ 我这份只支持通道 1 的实现是**重复**，且会导致同一行写两次',
                        '       ⇒ 删除；以后一律走 `__l2ListenerApply` / `_listenerApplyFor`',
                        '       ``` */']

    # ② 删掉挂载点
    for i, l in enumerate(lines):
        if '_applyListenerChange(g);' in l and 'typeof' in l:
            print('删除挂载点 L%d' % (i + 1))
            lines[i] = ('      /* S585-REMOVED：挂载点已删除（原实现在 play() 内自行发通道 1/3） */')
            break

    out = '\n'.join(lines)
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())