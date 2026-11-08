#!/usr/bin/env python3
"""S761 修正 FIXED_DT_MS：16.667(60Hz) → **20（50Hz）** + 量纲四条防护。

## 🔴 审核的纠正正确，我 S759 的数值依据错了（差 20%）
```
我 S759 写：FIXED_DT_MS = 1000/60 = 16.667（理由"与 Unity targetFrameRate 60 对齐"）
审核纠正：`targetFrameRate` 与 `fixedDeltaTime` 是**两个不同的东西**
   · `slot0.frameRate = Application.targetFrameRate or 60`（live2ddrag.lua:15）
     —— 该变量**全文件只在 L15 赋值，从未被使用**
   · `Time.fixedDeltaTime` 是 Unity 引擎常量，默认 **0.02s = 50Hz**
```

## 我实测确认的证据链（完整，闭合）
```
event.lua:223   FixedUpdate = function(slot0)        ← slot0 = FixedUpdate 的参数
event.lua:224       uv0:SetFixedDelta(slot0)         ← 把 FixedUpdate 参数传下去
time.lua:45     SetFixedDelta = function (slot0, slot1)
time.lua:46         uv0.deltaTime = slot1
time.lua:47         uv0.fixedDeltaTime = slot1       ← = FixedUpdate 的参数
time.lua:70     fixedDeltaTime = 0                   ← 初始 0（未设过）
⇒ **`fixedDeltaTime` = Unity FixedUpdate 的步长**
⇒ Unity 默认 `Time.fixedDeltaTime` = **0.02 秒 = 50Hz**
⇒ 真源未显式赋值（grep 全库只有 `SetFixedDelta` 一个写入点）
⇒ **FIXED_DT_MS = 20**（不是 16.667）
```
⚠️ 附带发现：`time.lua:46` 把 `deltaTime` 也设成同一值 —— 这是 Unity 的**标准行为**
（FixedUpdate 期间 `Time.deltaTime == Time.fixedDeltaTime`），不是本项目特有。

## 量纲四条防护（审核要求）
```
① 单一单位声明：模块顶部写"本层内部一律毫秒"
② 边界零转换：dur 来源 map.json 的 `smooth` 本就是毫秒 ⇒ 不做任何转换
③ 出口带单位名：`__l2SmoothDurOverride` → `__l2SmoothDurOverrideMs`（保留旧名别名）
④ 量纲断言：dur < 1 时置 `__l2SmoothWarnUnit='SUSPECT_SECONDS'`
   （因为真源 smooth 最小非零值是 1ms，dur<1 几乎不可能 ⇒ 抓"有人按秒传 0.1"）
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
    if 'S761' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 修正 FIXED_DT_MS = 20 + 补证据链注释
    OLD1 = """         ⚠️ 后来人注意：**本层内部一律毫秒**，不要混入秒。
         ⚠️ headless 帧率 ~3.5Hz ⇒ 每帧只推进 16.67ms ⇒ 比实时慢约 15 倍
            ⇒ 测试必须用 `__l2SmoothDurOverride` 拉长 dur（不是改 dt） */
      const FIXED_DT_MS = 1000 / 60;      /* 16.667ms，对齐 Unity targetFrameRate 60 */"""

    NEW1 = """         ⚠️ 后来人注意：**本层内部一律毫秒**，不要混入秒。
         ⚠️ headless 帧率 ~3.5Hz ⇒ 每帧只推进 20ms ⇒ 比实时慢约 15 倍
            ⇒ 测试必须用 `__l2SmoothDurOverrideMs` 拉长 dur（不是改 dt）
         ## 🔴 S761 数值修正：16.667(60Hz) → **20(50Hz)**
         ```
         我 S759 写的 1000/60 是**从 `targetFrameRate` 推的** ⇒ 错：
           · `slot0.frameRate = Application.targetFrameRate or 60`（live2ddrag.lua:15）
             —— **全文件只在 L15 赋值，从未被使用**
           · `Time.fixedDeltaTime` 是另一个东西 ⇒ Unity 默认 **0.02s = 50Hz**
         实测确认的证据链（完整闭合）：
           event.lua:223  FixedUpdate = function(slot0)     ← slot0 = FixedUpdate 参数
           event.lua:224      uv0:SetFixedDelta(slot0)
           time.lua:47        uv0.fixedDeltaTime = slot1    ← = FixedUpdate 的参数
           time.lua:70    fixedDeltaTime = 0                ← 初始 0，未显式设过
         ⇒ fixedDeltaTime = Unity FixedUpdate 步长 = **0.02s = 50Hz**
         ⇒ **FIXED_DT_MS = 20**（差 20%：3000ms 平滑会差 600ms，用户可感知）
         ```
         ⚠️ 附带：`time.lua:46` 把 `deltaTime` 也设成同值 —— 这是 Unity 标准行为
            （FixedUpdate 期间 `Time.deltaTime == Time.fixedDeltaTime`），非本项目特有。 */
      const FIXED_DT_MS = 20;             /* 50Hz，依据 Unity Time.fixedDeltaTime 默认 0.02s */"""

    if OLD1 not in t:
        print('FAIL: FIXED_DT_MS 锚点未找到')
        return 1
    t = t.replace(OLD1, NEW1, 1)

    # ② 量纲断言（dur < 1 报警）
    OLD2 = """                _st.elapsed=Math.min(_st.elapsed+FIXED_DT_MS, _st.dur);"""
    NEW2 = """                /* S761 量纲断言：真源 smooth 最小非零值是 1ms
                   ⇒ dur < 1 几乎不可能 ⇒ 说明有人按**秒**传了（如 0.1）
                   ⇒ 置告警标记，供探针抓出 */
                if(_st.dur>0 && _st.dur<1){
                  try{ window.__l2SmoothWarnUnit='SUSPECT_SECONDS'; }catch(e){}
                }
                _st.elapsed=Math.min(_st.elapsed+FIXED_DT_MS, _st.dur);"""
    if OLD2 in t:
        t = t.replace(OLD2, NEW2, 1)
        print('  ✅ 量纲断言已加')
    else:
        print('  ⚠️ elapsed 锚点未找到（量纲断言未加）')

    # ③ 出口带单位名 + 保留旧别名
    OLD3 = """        const ov=window.__l2SmoothDurOverride;
        if(ov && ov[pid]!==undefined) return +ov[pid]||0;"""
    NEW3 = """        /* S761 出口带单位名（防"传值按秒理解"）：
           `__l2SmoothDurOverrideMs` 是正名；`__l2SmoothDurOverride` 保留为别名 */
        const ov=(window.__l2SmoothDurOverrideMs
                  || window.__l2SmoothDurOverride);
        if(ov && ov[pid]!==undefined) return +ov[pid]||0;"""
    if OLD3 in t:
        t = t.replace(OLD3, NEW3, 1)
        print('  ✅ 出口单位名已加')
    else:
        print('  ⚠️ 覆盖出口锚点未找到')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())