#!/usr/bin/env python3
"""S803 采纳审核方案：Live2D 自己钳 dt 上限（1000ms），保住 PIXI 的保护意图。

## 为什么即使 S802 没测出爆炸也要加（审核理由 + 我的实测）
```
S802 实测（动作推进中喂 5×600000ms）：
  elapsedTime 前进 **605862 ms**（大 delta 确实被吃进去了）
  物理参数（AngleX/Y/Breath/BodyAngleZ）全 0 / 无 NaN / 无超界
  ⇒ **数值层未观察到爆炸**

但审核的担忧仍成立：
  · "跳帧"是**视觉**现象，数值不崩 ≠ 用户不觉察
    （曲线瞬间推进 600 秒 ⇒ 动作直接跳到末态 ⇒ 用户看到"动作消失了"）
  · 我这个模型（ougen_8）物理参数恰好都是 0（可能没配 physics3 或该动作不驱动）
    ⇒ **不代表所有 264 个模型都安全**
  · PIXI 设 100ms 的初衷就是防这个 ⇒ 我把它拆成 Infinity = **把保护完全去掉**

⇒ 处置：**采纳审核的折中方案**——Ticker 不限速（无全局副作用）+ Live2D 自己钳 1000ms
   1000ms 比 PIXI 的 100ms 宽容 **10 倍** ⇒ 覆盖 <10fps 的掉帧；
   又比 Infinity 安全 ⇒ 后台切回最多推进 1 秒（而不是 10 分钟）
```

## 实现（在 index.html 的 Ticker 修复块里追加）
```
① 保留 `maxFPS=0/minFPS=0`（让 Ticker 不钳，deltaMS = 真实间隔）
② 给 Live2DModel 的 `update(dt)` 打一层**钳制包装**：
   ```
   const _origUpdate = mdl.update.bind(mdl);
   mdl.update = function(dt){
     return _origUpdate(Math.min(dt, 1000));   // 上限 1000ms
   };
   ```
   ⇒ 只影响 Live2D，不动 PIXI
   ⇒ 且用的是 Live2DModel 的**公开方法** `update`（vendor 定义为公开）
```
⚠️ 注意：`mdl` 在 Ticker 修复块之后才创建（L2332 `await L2M.from(...)`）
   ⇒ 钳制包装必须放在 `mdl` 创建**之后**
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
    t = io.open(P, encoding='utf-8', newline='').read()
    if 'S803' in t:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in t else '\n'
    s = t.replace('\r\n', '\n')

    # 在 mdl 创建之后插入钳制包装
    OLD = ("    const mdl=await L2M.from(P+model+'/'+sk.live2dBase+'.model3.json',"
           "{autoInteract:false});")
    if OLD not in s:
        print('FAIL: mdl 创建锚点未找到')
        return 1

    NEW = OLD + """
    /* ═══════════════════════════════════════════════════════════════════
       🔴 S803 Live2D 自己钳 dt 上限（保住 PIXI 100ms 保护的本意）
       ═══════════════════════════════════════════════════════════════════
       ## 为什么需要（S794 把 PIXI 的钳制拆成了 Infinity）
       ```
       S794：Ticker.shared.minFPS=0 ⇒ _maxElapsedMS=Infinity ⇒ **完全无上限**
         ⇒ 用户切到后台 10 分钟再切回 ⇒ delta 可能是 600000ms
         ⇒ Live2D elapsedTime += dt ⇒ **瞬间推进 600 秒**
         ⇒ 动作曲线直接跳到末态 ⇒ 用户看到"动作消失了"
       ```
       ## S802 实测（动作推进中喂 5×600000ms）
       ```
       elapsedTime 前进 **605862 ms**（大 delta 确实被吃进去了）
       物理参数全 0 / 无 NaN / 无超界 ⇒ **数值层未崩**
       但"跳帧"是**视觉**现象 ⇒ 数值不崩 ≠ 用户不觉察
       且本模型物理参数恰好都是 0 ⇒ **不代表 264 个模型都安全**
       ```
       ## 修法（审核方案，折中）
       ```
       · Ticker 不限速（maxFPS=0/minFPS=0）⇒ deltaMS = 真实间隔（修掉慢 5.5 倍）
       · Live2D **自己钳 1000ms** ⇒ 覆盖 <10fps 掉帧（比 PIXI 的 100ms 宽容 10 倍），
         又防后台切回跳 600 秒
       · 只包装 Live2DModel 的公开方法 `update`，**不动 PIXI、不动 vendor**
       ```
       ## 判据
       ```
       1000ms = 1fps ⇒ 帧率 ≥1fps 时不触发（覆盖所有真实使用场景）
       后台切回最多推进 1 秒 ⇒ 动作最多跳 1 秒，而不是 10 分钟
       ``` */
    try{
      const _DT_CAP_MS = 1000;
      const _origUpdate = mdl.update.bind(mdl);
      let _capHits = 0;
      mdl.update = function(dt){
        const capped = Math.min(dt, _DT_CAP_MS);
        if(capped !== dt){ _capHits++; }
        return _origUpdate(capped);
      };
      window.__l2DtCap = {cap_ms: _DT_CAP_MS, hits: ()=>_capHits,
                          installed: true};
    }catch(e){
      try{ window.__l2DtCap = {installed: false, err: String(e&&e.message||e)}; }
      catch(e2){}
    }"""

    s = s.replace(OLD, NEW, 1)

    if md5(P) != before:
        io.open(P, 'w', encoding='utf-8', newline=nl).write(s.replace('\n', nl))
        print('OK md5 %s -> %s' % (before, md5(P)))
    else:
        print('无改动')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())