#!/usr/bin/env python3
"""S517 修真缺陷：`_wdvSkipIdx` 把 mid-clip 中间值锁进存档 ⇒ 参数永久卡死。

## 真根因（纯静态分析即可定，不需要跑 Chrome）
```
① `_ensureSaveParamsHook`（L2906-2940）对 `_wdvSkipIdx` 里的参数做：
     setParameterValueByIndex(i, sp[i])   ← 把当前值临时设成**存档值**
     orig()                                ← saveParameters 存回去（= 存档不变）
     再恢复当前值
   ⇒ 效果：**存档锁住上一次写入的值**

② `_writeDefaults`（L2994-3014）在切换待机组时构造 `_skip`：
     if(ps.has(pid)) continue;                       // 目标变体有曲线 ⇒ 不动
     if(prev && (!prev.has(pid) || |cur-d|<0.01)) continue;
        // ↑ 只有「上一变体摆过(有曲线) 且 值非零」才进 skip
     _skip.add(i);
   ⇒ **ButtHeart1 恰好满足**：touch_idle11 摆它到 8~12（非零），
     而 idle 变体没有它的"有效曲线"⇒ 进 skip

③ 于是：mid-clip 某帧 saved[i] == 10.7499 ⇒ 之后每帧
     loadParameters() 把它复原成 10.7499 ⇒ **永久卡死，永不到 0**
```

## 为什么它只在"连跑"时出现
```
probe_835（进页面后**立刻**播 touch_idle24）：没有经过 touch_idle11 的
  切组过程 ⇒ `_wdvPrev` 为空 ⇒ `_skip` 构造路径不同 ⇒ 不锁
verify_heart（先播 touch_idle11 → 等 → 播 touch_idle24）：
   经过完整切组 ⇒ 且中途采到 10.7499 ⇒ 锁死
⇒ **这就是"单跑过、连跑偶发"的真正机制**（不是采样时机，是存档锁死）
```

## 修法（只改一处，语义清晰）
```
`_writeDefaults` 加入 skip 时，**必须同时把 `sp[i]` 写成目标默认值 d**，
不能保留 mid-clip 的中间值：
    原：_skip.add(i);  （sp[i] 留着 10.7499）
    改：_skip.add(i); sp[i]=d;   （存档直接对齐默认值 ⇒ loadParameters 复原成 d）
⇒ 这样"跳过保存"的语义仍是"不参与本帧保存"，但存档被**显式对齐**到默认值，
  而不是锁在中间值上
⇒ 与 L3014 已有的 `sp[i]=d` 一致（那里只在"值非零"分支做，本例走的是 continue 分支）
```
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S517' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 定位 `_skip.add(i);`（L3009）
    tgt = None
    for i, l in enumerate(lines):
        if l.strip() == '_skip.add(i);':
            tgt = i
            break
    if tgt is None:
        print('FAIL: cannot find `_skip.add(i);`')
        return 1
    print('L%d: %s' % (tgt + 1, lines[tgt].strip()))

    # 检查下一行是否已有 sp 处理
    nxt = lines[tgt + 1].strip() if tgt + 1 < len(lines) else ''
    print('下一行: %s' % nxt[:90])

    NEW = '''          _skip.add(i);
          /* ═══ 🔴 S517 **存档对齐默认值**（修 mid-clip 中间值锁死）═══
             ## 真缺陷（纯静态分析定位，实测症状 = 参数停在 10.7499 永不到 0）
             ```
             ① `_ensureSaveParamsHook`（L2906-2940）对 `_wdvSkipIdx` 里的参数：
                  setParameterValueByIndex(i, sp[i]) → orig() → 恢复当前值
                  ⇒ **存档锁住上一次写入的值**
             ② 本处 `_skip.add(i)` 只把索引加进跳过集，**不改 sp[i]**
                ⇒ 若此刻 sp[i] 恰好是 mid-clip 的中间值（ButtHeart1=10.7499）
                ⇒ 之后每帧 loadParameters() 复原成 10.7499 ⇒ **永久卡死**
             ③ 为什么"单跑过、连跑偶发"：probe_835 进页面后**立刻**播，
                没经过 touch_idle11 的切组 ⇒ `_wdvPrev` 为空 ⇒ 不走这条路径
                verify_heart 先播 touch_idle11（把它摆到 8~12）再播 ⇒ 走这条 ⇒ 锁死
             ```
             ## 修法
             ```
             "跳过保存"的语义是「不参与本帧保存」，不是「保留中间值」
             ⇒ 把 sp[i] **显式对齐到默认值 d**，让 loadParameters 复原成 d
             ⇒ 与下方已有的 `sp[i]=d`（值非零分支）语义一致
             ```
             ⚠️ 目标变体**有**该参数曲线的（`ps.has(pid)`）在 L3000 就 `continue` 了，
               所以这里对齐默认值不影响"曲线自己负责"的参数。 */
          try{
            const sp2=core2._savedParameters;
            if(sp2 && i<sp2.length) sp2[i]=d;
          }catch(e){}'''

    lines[tgt] = NEW
    out = nl.join(lines)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))

    # node 语法检查（提取所有 <script> 块过于复杂，用项目自带 checker）
    r = subprocess.run([sys.executable, 'scripts/diag/check_js_balance.py'],
                       cwd=r'D:\azurlane-assetbundle-toolkit',
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', creationflags=0x08000000)
    print('js_balance: %s' % (r.stdout or '').strip().split('\n')[-1][:80])
    return 0 if r.returncode == 0 else 3


if __name__ == '__main__':
    sys.exit(main())