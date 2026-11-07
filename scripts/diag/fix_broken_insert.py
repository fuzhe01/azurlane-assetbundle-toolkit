#!/usr/bin/env python3
"""S566 撤掉 S560 的错误插入，重新插到正确位置（`_zoneStateFor` 闭合之后）。

## 致命结构错误（S560 造成的）
```
L2657  const _zoneStateFor=(drawName)=>{      ← 函数体开始
L2663    我在这里插了 _applyListenerChange     ← **拦腰截断**
L2790  try{ window.__l2ApplyListenerChange=... }
L2792  for(const e of rows){ ... }             ← 这是 _zoneStateFor 的剩余部分
L2800  };                                      ← _zoneStateFor 才闭合

⇒ `_zoneStateFor` 的函数体被我劈成两半；中间的 _applyListenerChange
  定义嵌进了它的体内 ⇒ 只有 _zoneStateFor 被**调用**时才执行到
⇒ 而 _zoneStateFor 从来没被调用 ⇒ L2790 的导出永不执行
⇒ __l2ApplyListenerChange 恒 undefined
⇒ **`node --check` 没报错**，因为两段恰好拼成合法结构（同类"静默"事故，本轮第 10 次）
```

## 修法
```
① 删掉 L2663 起我插入的整段（IMPL）
② 在 `_zoneStateFor` **闭合之后**（L2800 的 `};` 之后）重新插入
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
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 定位我插入的段：从 `/* ═══...S560` 注释块开头 到 `try{ window.__l2ApplyListenerChange=...`
    st = None
    for i, l in enumerate(lines):
        if '🔴 S560 实现 `listener_data.change`' in l:
            # 往上找到注释块开头 `/* `
            k = i
            while k > 0 and '/*' not in lines[k]:
                k -= 1
            st = k
            break
    en = None
    if st is not None:
        for i in range(st, len(lines)):
            if 'window.__l2ApplyListenerChange=_applyListenerChange' in lines[i]:
                en = i
                break
    if st is None or en is None:
        print('FAIL: 找不到 S560 插入段（st=%r en=%r）' % (st, en))
        return 1
    print('S560 段: L%d .. L%d（共 %d 行）' % (st + 1, en + 1, en - st + 1))

    removed = lines[st:en + 1]

    # ② 找 `_zoneStateFor` 的真实闭合点（它剩余部分的 `};`）
    zone_start = None
    for i in range(max(0, st - 30), min(st + 200, len(lines))):
        if 'const _zoneStateFor=(drawName)=>{' in lines[i]:
            zone_start = i
            break
    zone_end = None
    if zone_start is not None:
        depth = 0
        for i in range(zone_start, len(lines)):
            depth += lines[i].count('{') - lines[i].count('}')
            if depth <= 0 and i > zone_start:
                zone_end = i
                break
    if zone_end is None:
        print('FAIL: 找不到 _zoneStateFor 闭合点')
        return 1
    print('_zoneStateFor: L%d .. L%d' % (zone_start + 1, zone_end + 1))

    # ③ 先删，再把 removed（去掉它的外层注释的「拦腰」性质）插到 zone_end 之后
    new_lines = lines[:st] + lines[en + 1:]
    # 重算 zone_end（因为删了中间的段）
    zs2 = None
    for i, l in enumerate(new_lines):
        if 'const _zoneStateFor=(drawName)=>{' in l:
            zs2 = i
            break
    ze2 = None
    if zs2 is not None:
        depth = 0
        for i in range(zs2, len(new_lines)):
            depth += new_lines[i].count('{') - new_lines[i].count('}')
            if depth <= 0 and i > zs2:
                ze2 = i
                break
    if ze2 is None:
        print('FAIL: 删除后找不到 _zoneStateFor 闭合点')
        return 1
    print('删除后 _zoneStateFor 闭合于 L%d' % (ze2 + 1))

    new_lines[ze2 + 1:ze2 + 1] = [''] + removed + ['']
    out = nl.join('\n'.join(new_lines).split('\n'))

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())