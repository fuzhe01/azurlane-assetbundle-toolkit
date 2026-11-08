#!/usr/bin/env python3
"""S759 P0-④：平滑层 dt 改**固定步长**（与真源 `fixedDeltaTime` 对齐）。

## 审核的判定
```
真源 L824: CustomSmoothValue(..., parameterSmooth, **Time.fixedDeltaTime**)
⇒ 传入的是 fixedDeltaTime **常量**，而 parameterSmooth 是累加器
⇒ updateParameterValue 每帧调一次 ⇒ **每帧只加一次 fixedDeltaTime**
⇒ **真源确实是"每帧固定加一次" ⇒ 低帧率会变慢**（不是补偿）
⇒ 而"低帧率变慢"是**用户可见的**（30fps 玩家看到的动作就是慢的）
⇒ 画廊目的是**复现游戏行为** ⇒ 若用真实 dt（低帧率会补偿）⇒ **与游戏不一致**
```

## 量纲（审核指出的坑）
```
真源 L40-41: `slot0.smooth = slot1.smooth / 1000` ⇒ 内部一律**秒**
⇒ 若改成固定步长后 dt=1/60 **秒** 而 dur=1500 **毫秒** ⇒ **差 1000 倍**

## 我的选择：**内部保持毫秒**，理由
```
dur 的来源（map.json 的 `smooth` 字段）本身就是**毫秒**
⇒ 改秒要做两次转换（读入 /1000、输出 *1000）⇒ 引入出错面
⇒ 只要 dur 与 dt **同为毫秒** ⇒ 自洽（k = elapsed/dur 是无量纲比值）
⇒ FIXED_DT_MS = 1000/60 = 16.667ms
```
⚠️ 并在注释里写明"本层内部一律毫秒"，防后来人混用。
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
    if 'S759' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 定义 FIXED_DT_MS（放在 _smSt 声明旁边）
    OLD1 = "      const _smSt=Object.create(null);      /* param → {start,target,dur,elapsed} */"
    NEW1 = """      /* ═══ 🔴 S759 固定步长（与真源 `Time.fixedDeltaTime` 对齐）═══
         ## 真源依据（审核判定）
         ```
         L824: CustomSmoothValue(..., parameterSmooth, **Time.fixedDeltaTime**)
         ⇒ 传入 fixedDeltaTime **常量**，parameterSmooth 是累加器
         ⇒ updateParameterValue 每帧调一次 ⇒ **每帧只加一次**
         ⇒ **低帧率会变慢**（不是补偿）—— 而这是**用户可见的真源行为**
         ⇒ 若用真实 dt（低帧率补偿）⇒ 画廊比游戏"快" ⇒ **行为错误**
         ```
         ## 量纲（审核指出的坑，必须防）
         ```
         真源 L40-41: `slot0.smooth = slot1.smooth / 1000` ⇒ 内部一律**秒**
         ⇒ 若 dt=1/60 **秒** 而 dur=1500 **毫秒** ⇒ **差 1000 倍**
         ⇒ 本层选择**内部一律毫秒**（因为 dur 的来源 map.json `smooth` 就是毫秒）
         ⇒ **只要 dur 与 dt 同为毫秒 ⇒ 自洽**（k=elapsed/dur 是无量纲比值）
         ```
         ⚠️ 后来人注意：**本层内部一律毫秒**，不要混入秒。
         ⚠️ headless 帧率 ~3.5Hz ⇒ 每帧只推进 16.67ms ⇒ 比实时慢约 15 倍
            ⇒ 测试必须用 `__l2SmoothDurOverride` 拉长 dur（不是改 dt） */
      const FIXED_DT_MS = 1000 / 60;      /* 16.667ms，对齐 Unity targetFrameRate 60 */
      const _smSt=Object.create(null);      /* param → {start,target,dur,elapsed} */"""
    if OLD1 not in t:
        print('FAIL: _smSt 锚点未找到')
        return 1
    t = t.replace(OLD1, NEW1, 1)

    # ② 累加改用固定步长（保留真实 dt 供诊断）
    OLD2 = "                _st.elapsed=Math.min(_st.elapsed+__smDt, _st.dur);"
    NEW2 = """                /* S759 固定步长（真源 `Time.fixedDeltaTime` 语义）：
                   低帧率下**变慢**是正确行为 —— 与游戏一致。
                   `__smDt`（真实经过时间）只留作诊断，**不参与推进**。 */
                _st.elapsed=Math.min(_st.elapsed+FIXED_DT_MS, _st.dur);"""
    if OLD2 not in t:
        print('FAIL: elapsed 累加锚点未找到')
        return 1
    t = t.replace(OLD2, NEW2, 1)

    # ③ 诊断字段补 fixedDt 与 realDt
    OLD3 = """                    k:_k, dt:__smDt, t:__smNow};"""
    NEW3 = """                    k:_k, dt:FIXED_DT_MS, realDt:__smDt,
                    mode:'fixed', t:__smNow};"""
    if OLD3 in t:
        t = t.replace(OLD3, NEW3, 1)
        print('  ✅ 诊断字段已加 dt/realDt/mode')
    else:
        print('  ⚠️ 诊断字段锚点未找到')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())