#!/usr/bin/env python3
"""S716 把插值公式暴露为**纯函数出口**，影子层内部调用它（同一份代码）。

## 为什么（S714/S715 暴露的两个不可行）
```
① headless 帧间隔 ~285ms，而真源 smooth 中位数 100ms
   ⇒ 帧间隔 > 平滑时长 ⇒ 采不到中间值
② 用 setTimeout 高频 put 目标 ⇒ 与产品**每帧自己的 put**竞态
   ⇒ target 反复重置 ⇒ elapsed 停在同一值 ⇒ 测不出
⇒ **端到端验短时平滑在 headless 里不可行**
```

## 正确做法（审核的"验算法 vs 验集成"分离）
```
· 验**算法** ⇒ 用纯函数（不受产品干扰）
· 验**集成** ⇒ 等第 3 步切换后做端到端冒烟（长时长 + 有头或手动驱动）
```

## 关键要求：纯函数必须与影子层**共用同一份实现**
```
若纯函数另写一份 ⇒ "验的和跑的不是一个" ⇒ 假绿
⇒ 做法：`_smCalc(start,target,dur,elapsed)` 定义一次，
   影子层**调用它**，出口 `window.__l2SmoothCalc` 也指向它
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
    if 'S716' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 定义纯函数（放在 _smDurOf 之前）
    OLD1 = "      const _smDurOf=(pid)=>{ try{"
    NEW1 = """      /* ═══ 🔴 S716 插值公式的**唯一定义**（真源 `live2dextend.lua:156-164`）═══
         ```lua
         slot3 = min(max((slot3 or 0) + (slot4 or Time.deltaTime), 0), slot2)
         return slot0 + (slot1 - slot0) * slot3 / slot2, slot3
         ```
         ⇒ `start + (target-start) * clamp(elapsed,0,dur)/dur`
         ## 为什么抽成纯函数
         ```
         S714/S715 实测两条不可行：
           ① headless 帧间隔 ~285ms > 真源 smooth 中位数 100ms ⇒ 采不到中间值
           ② 高频 put 目标 ⇒ 与产品**每帧自己的 put**竞态 ⇒ target 反复重置
         ⇒ 端到端验短时平滑在 headless 里不可行
         ⇒ **验算法用纯函数；验集成留到第 3 步端到端冒烟**
         ⚠️ 纯函数必须与影子层**共用同一份实现**，否则"验的和跑的不是一个"⇒ 假绿
         ``` */
      const _smCalc=(start, target, dur, elapsed)=>{
        const d=(typeof dur==='number'&&dur>0)? dur : 0;
        if(d<=0) return target;                      /* 无平滑 ⇒ 直接给目标 */
        const e=Math.min(Math.max(elapsed||0, 0), d);
        return start + (target - start) * e / d;
      };
      const _smDurOf=(pid)=>{ try{"""
    if OLD1 not in t:
        print('FAIL: _smDurOf 锚点未找到')
        return 1
    t = t.replace(OLD1, NEW1, 1)

    # ② 影子层改用 _smCalc（保证同一份实现）
    OLD2 = """                _st.elapsed=Math.min(_st.elapsed+__smDt, _st.dur);
                const _k=(_st.dur>0)? (_st.elapsed/_st.dur) : 1;
                const _sv=_st.start+(_st.target-_st.start)*_k;"""
    NEW2 = """                _st.elapsed=Math.min(_st.elapsed+__smDt, _st.dur);
                const _k=(_st.dur>0)? (_st.elapsed/_st.dur) : 1;
                /* S716 用**同一个** _smCalc（不另写公式 ⇒ 不会"验的和跑的不是一个"） */
                const _sv=_smCalc(_st.start, _st.target, _st.dur, _st.elapsed);"""
    if OLD2 not in t:
        print('FAIL: 影子层插值锚点未找到')
        return 1
    t = t.replace(OLD2, NEW2, 1)

    # ③ 注册出口
    OLD3 = """      try{
        window.__l2SmoothShadow={};
        window.__l2SmoothReset=_smReset;
        window.__l2SmoothCfg=window.__l2SmoothCfg||{on:false};
      }catch(e){}"""
    NEW3 = """      try{
        window.__l2SmoothShadow={};
        window.__l2SmoothReset=_smReset;
        window.__l2SmoothCfg=window.__l2SmoothCfg||{on:false};
        /* S716 纯函数出口：验算法用（与影子层共用 _smCalc） */
        window.__l2SmoothCalc=_smCalc;
        /* 真源公式的独立复算（离线对照用；故意在出口里另写一遍，
           以便"影子值 vs 复算值"能交叉验证——若两者不等说明 _smCalc 有 bug） */
        window.__l2SmoothExpect=(start,target,dur,elapsed)=>{
          const d=(typeof dur==='number'&&dur>0)? dur : 0;
          if(d<=0) return target;
          const e=Math.min(Math.max(elapsed||0, 0), d);
          return start + (target - start) * (e / d);
        };
      }catch(e){}"""
    if OLD3 not in t:
        print('FAIL: 出口锚点未找到')
        return 1
    t = t.replace(OLD3, NEW3, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())