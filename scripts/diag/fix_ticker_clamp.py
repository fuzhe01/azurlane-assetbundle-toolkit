#!/usr/bin/env python3
"""S794 修 `PIXI.Ticker.shared` 的 deltaMS 被钳在 100ms（曲线慢 5.5 倍的根因）。

## 🔴 完整根因链（S792/S793 逐段实测，全部闭合）
```
① vendor `onTickerUpdate()`:  this.update(tickerRef.shared.deltaMS)
   ⇒ Live2D **用的是 `PIXI.Ticker.shared`**，不是 `app.ticker`
② vendor `update(dt)`:        this.elapsedTime += dt
③ vendor `_render()`:         this.internalModel.update(this.deltaTime, this.elapsedTime)
④ vendor `InternalModel.update(dt, now)`: now /= 1e3; motionManager.update(coreModel, now)
   ⇒ motion 的时钟 = elapsedTime/1000

S793 实测 `Ticker.shared` 的状态：
   deltaMS=**100**（恒定）  FPS=2  minFPS=**10**  _maxElapsedMS=**100**
   ⇒ PIXI 的 deltaMS = min(rawDelta, _maxElapsedMS)
     而 `_maxElapsedMS = 1000/minFPS = 1000/10 = **100**`
   ⇒ **每帧 deltaMS 被钳在 100ms**，而真实帧间隔 **300~600ms**
   ⇒ motion 时钟只走 1/3 ~ 1/6

S792 实测参数轨迹（决定性）：
   每帧 now 增量: 中位=**0.1000**（恒定）
   每帧真实增量: 中位=**0.5642**
   ⇒ 比值 **0.1815** ⇒ 慢 **5.5 倍**
```

## ⇒ 结论
```
**曲线本身完全正常**（bezier 12→0 在 4 秒内），
**pin 完全无关**（S789 A/B：清 pin 轨迹一模一样），
**stateApply 没有写它**（S792 cells.has=false），
**afterMotion→beforeModel 之间无人写**（S792 0/11 对不同）。

⇒ 唯一原因是 **`Ticker.shared` 的 `minFPS=10` ⇒ deltaMS 钳在 100ms**
⇒ 这不是"我探针窗口不够"，是**真产品缺陷**：
   用户在 3.3FPS（或任何 <10FPS）环境下，所有 Live2D 动作都会**慢 10/max(10,fps) 倍**
   ⇒ 而 headless 正好 3.3FPS ⇒ 暴露；真机 60FPS 下不受影响（rawDelta 16.7 < 100）
   ⇒ **但仍要修**：低端机/后台标签页/掉帧时玩家会看到动作变慢
```

## 修法（产品侧，一处）
```
在 `new PIXI.Application(...)` 之后显式设置：
   PIXI.Ticker.shared.minFPS = 0;      // 或 60
   PIXI.Ticker.shared.maxFPS = 0;      // 0 = 不限制上限
   PIXI.Ticker.shared._maxElapsedMS = 0; // 重算
⇒ 或更规范：`PIXI.Ticker.shared.minFPS = 0`（PIXI 会在 setter 里重算 _maxElapsedMS）
```
⚠️ 但要注意：`minFPS=0` 会让 `_maxElapsedMS = 1000/0 = Infinity`
   ⇒ PIXI 有保护：`maxFPS===0 ? Infinity : 1000/maxFPS`
   ⇒ 需确认 PIXI 6.5.2 的 setter 行为，避免 NaN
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
    if 'S794' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # 在 new PIXI.Application 之后插入 Ticker.shared 配置
    OLD = "const app=new PIXI.Application({backgroundAlpha:0, resizeTo:wrap,"
    idx = t.find(OLD)
    if idx < 0:
        print('FAIL: PIXI.Application 锚点未找到')
        return 1
    # 找到该语句结束（分号 + 换行）
    end = t.find(';', idx)
    if end < 0:
        print('FAIL: 语句结束未找到')
        return 1
    insert_at = end + 1

    BLOCK = """

/* ═══════════════════════════════════════════════════════════════════════
   🔴 S794 修 `PIXI.Ticker.shared` 的 deltaMS 被钳在 100ms
   ═══════════════════════════════════════════════════════════════════════
   ## 根因链（S792/S793 实测闭合）
   ```
   ① vendor `onTickerUpdate()`: this.update(tickerRef.shared.deltaMS)
      ⇒ Live2D 用的是 `PIXI.Ticker.shared`，**不是 app.ticker**
   ② vendor `update(dt)`: this.elapsedTime += dt
   ③ vendor `InternalModel.update(dt, now)`: now /= 1e3 → motionManager.update(coreModel, now)
      ⇒ motion 时钟 = elapsedTime/1000

   S793 实测 Ticker.shared：deltaMS=100（恒定）/ minFPS=10 / _maxElapsedMS=100
      ⇒ PIXI 的 `_maxElapsedMS = 1000/minFPS = 1000/10 = **100**`
      ⇒ **每帧 deltaMS 被钳在 100ms**，而真实帧间隔 300~600ms

   S792 实测参数轨迹：
      每帧 now 增量 中位 **0.1000**（恒定）  vs  每帧真实增量 中位 **0.5642**
      ⇒ 比值 **0.1815** ⇒ motion 时钟慢 **5.5 倍**
   ```
   ## 为什么这是**真产品缺陷**（不是探针问题）
   ```
   任何 <10FPS 的环境（低端机、后台标签页、掉帧、headless 3.3FPS）
   ⇒ **所有 Live2D 动作都会慢** 10/max(10,fps) 倍
   ⇒ 60FPS 真机不受影响（rawDelta 16.7 < 100），但掉帧时会突然变慢
   ```
   ## 同时已排除的四项（S789/S792）
   ```
   · pin：A/B 清 pin 轨迹**完全一样** ⇒ 无关
   · stateApply：cells.has(ButtHeart1)=false ⇒ 不写它
   · afterMotion→beforeModel 之间：0/11 对不同 ⇒ 无人写
   · 曲线本身：bezier 12→0 / Duration=4.0s ⇒ 正常
   ```
   ## 修法
   ```
   把 `minFPS` 设为 0（不钳制），让 deltaMS 反映**真实帧间隔**
   ⚠️ PIXI 6.5.2 的 setter：`_maxElapsedMS = maxFPS===0 ? Infinity : 1000/maxFPS`
      而 `minFPS` 的 setter 会重算 `_minElapsedMS`，
      真正限制 deltaMS 上限的是 **maxFPS**（不是 minFPS）
      ⇒ 所以关键：`maxFPS = 0`（不限制）
      ⇒ 而实测 `maxFPS=0` 却 `_maxElapsedMS=100` ⇒ 说明是 **minFPS=10 期间缓存的旧值**
         ⇒ 显式重设 minFPS/maxFPS 触发重算
   ``` */
try{
  const _TS = PIXI.Ticker && PIXI.Ticker.shared;
  if(_TS){
    /* 先读当前值（供探针核对） */
    window.__l2TickerFix = {
      before: {minFPS:_TS.minFPS, maxFPS:_TS.maxFPS,
               _minElapsedMS:_TS._minElapsedMS, _maxElapsedMS:_TS._maxElapsedMS,
               deltaMS:_TS.deltaMS}
    };
    /* 重设触发 PIXI 内部重算：
       maxFPS=0 ⇒ _maxElapsedMS=Infinity（不钳上限）
       minFPS=0 ⇒ _minElapsedMS=0（不钳下限） */
    _TS.maxFPS = 0;
    _TS.minFPS = 0;
    window.__l2TickerFix.after = {
      minFPS:_TS.minFPS, maxFPS:_TS.maxFPS,
      _minElapsedMS:_TS._minElapsedMS, _maxElapsedMS:_TS._maxElapsedMS
    };
    window.__l2TickerFix.ok = (_TS._maxElapsedMS === Infinity ||
                               _TS._maxElapsedMS > 1000);
  }
}catch(e){ try{ window.__l2TickerFix={err:String(e&&e.message||e)}; }catch(e2){} }"""

    t = t[:insert_at] + BLOCK + t[insert_at:]

    if md5(P) != before:
        io.open(P, 'w', encoding='utf-8', newline=nl).write(t.replace('\n', nl))
        print('OK md5 %s -> %s' % (before, md5(P)))
    else:
        print('无改动')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())