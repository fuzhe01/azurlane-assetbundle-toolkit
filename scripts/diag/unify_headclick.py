#!/usr/bin/env python3
"""S617 一次性理清 `out.headClick` 的赋值链（我在 S615/S616 反复覆盖它）。

## 事故模式（本轮重复 3 次）
```
S615 在 L285 写 `out.headClick={geom:...}`  ⇒ 早于 L451 的整对象覆盖 ⇒ 被丢
S610 在 L413 写 `out.headClick={drift:...}` ⇒ 同样被 L451 覆盖 ⇒ 被丢
S616 在 L333 写 `out.headClick={click:...}` ⇒ 同时把 S615 的 geom 也覆盖掉
⇒ 根因：**同一个对象在 3 个不同位置被整对象赋值**，每次都会丢掉前面的
```

## 修法（单一写入口）
```
① 在函数最前面声明 `const HC={}`（局部收集器）
② 所有诊断（geom / drift / click）都写进 `HC`
③ 最后 `out.headClick = Object.assign({}, HC, {wantName:...})` 只赋值一次
⇒ 结构上不可能再丢
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S617' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    lines = t.split('\n')
    # 打印当前所有 out.headClick 赋值点
    print('当前 out.headClick 赋值点:')
    for i, l in enumerate(lines):
        if l.strip().startswith('out.headClick=') or 'out.headClick =' in l:
            print('  L%-5d %s' % (i + 1, l.strip()[:80]))

    # ① 在 hi>=0 分支内声明 HC（紧跟 `const hi=core.getDrawableIndex...` 之后）
    anchor = None
    for i, l in enumerate(lines):
        if 'const hi=core.getDrawableIndex' in l:
            anchor = i
            break
    if anchor is None:
        print('FAIL: hi 锚点未找到')
        return 1

    # 在 anchor 之后找 `if(hi>=0){` 那行
    for i in range(anchor, min(anchor + 3, len(lines))):
        if 'if(hi>=0){' in lines[i]:
            lines.insert(i + 1,
                         '    const HC={};  /* S617 所有 headClick 诊断的唯一收集器'
                         '（避免整对象多次覆盖） */')
            print('已插入 HC 声明于 L%d' % (i + 2))
            break

    t = '\n'.join(lines)

    # ② 三处诊断改写 HC
    t = t.replace('out.headClick={geom:{', 'HC.geom={', 1)
    t = t.replace('out.headClick={click:_clickInfo};', 'HC.click=_clickInfo;', 1)
    t = t.replace('        out.headClick={drift:{', '        HC.drift={', 1)

    # ③ S615 早退分支要带上 HC
    OLD_EARLY = """    if(!_gxIn || !_gyIn){
      out.headClick.mode='GEOM_OFFSCREEN';
      out.headClick.ok=null;"""
    NEW_EARLY = """    if(!_gxIn || !_gyIn){
      out.headClick=Object.assign({}, HC);
      out.headClick.mode='GEOM_OFFSCREEN';
      out.headClick.ok=null;"""
    if OLD_EARLY in t:
        t = t.replace(OLD_EARLY, NEW_EARLY, 1)
    else:
        print('WARN: 早退分支锚点未找到')

    # ④ 最终赋值用 Object.assign 合并 HC
    OLD_FINAL = """    /* S615b 保留前面写入的 `geom` 与 `drift`，不要被整对象覆盖丢掉 */
    const _geomPrev=(out.headClick&&out.headClick.geom)||null;
    const _driftPrev=(out.headClick&&out.headClick.drift)||null;
    const _clickPrev=(out.headClick&&out.headClick.click)||null;
    out.headClick={wantName:(im.settings.hitAreas[0].Name),
      geom:_geomPrev, drift:_driftPrev, click:_clickPrev,
      want:candG"""
    NEW_FINAL = """    /* ═══ 🔴 S617 单一写入口：`Object.assign(HC, ...)` 合入所有诊断 ═══
       ## 修的是什么（本轮重复 3 次的事故）
       ```
       S615 在 L285 写 out.headClick={geom}  ⇒ 早于最终整对象覆盖 ⇒ 丢
       S610 在 L413 写 out.headClick={drift} ⇒ 同样被覆盖 ⇒ 丢
       S616 在 L333 写 out.headClick={click} ⇒ 连带把 geom 也覆盖掉
       ⇒ 根因：**同一对象在 3 处被整对象赋值**，每次丢前面
       ⇒ 现在改成先收集到 `HC`，最后 `Object.assign` 一次合入
       ``` */
    out.headClick=Object.assign({}, HC, {wantName:(im.settings.hitAreas[0].Name),
      want:candG"""
    if OLD_FINAL in t:
        t = t.replace(OLD_FINAL, NEW_FINAL, 1)
    else:
        print('WARN: 最终赋值锚点未找到')

    # 闭合 Object.assign 的括号：原来以 `pill:...textContent};` 结束
    OLD_END = """      pill:(document.getElementById('l2Hit')||{}).textContent};"""
    NEW_END = """      pill:(document.getElementById('l2Hit')||{}).textContent});"""
    if OLD_END in t:
        t = t.replace(OLD_END, NEW_END, 1)
    else:
        print('WARN: 结束锚点未找到')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())