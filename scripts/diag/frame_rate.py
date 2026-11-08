#!/usr/bin/env python3
"""S724 可复用的**帧率实测**工具（入库，供所有探针调用，不硬编码 300）。

## 为什么必须实测（审核的自评）
```
审核上轮报 `ticker.FPS 59.88`，本轮实测：
  rAF 真实回调 60 次：medianGapMs = **294.8**（3.39 Hz）
  同一时刻 ticker FPS = 2.30；挂计数器 3 秒 myCount=9 ⇒ 3 Hz
  对照 setInterval(0)：medianGapMs = 4ms（250 Hz）
⇒ **headless 下 rAF 与 ticker 都是 ~3.3Hz**
⇒ 59.88 那个读数是假的（瞬时值或别的时间点）
⇒ **凡是要传导给别人的性能数字，必须当场复测**（headless 帧率随负载变化，早前读数不可复用）

## 这条为什么影响**所有**历史探针判据
```
帧间隔 294.8ms > 150ms ⇒ 间隔 150ms 的"连续 3 次采样"**每两次之间可能跨 0~1 帧**
⇒ 有时采到同帧、有时跨帧 ⇒ **判据仍不稳**
⇒ 正确间隔必须 **>= 2 x 帧间隔 = 600ms**（确保每次采样跨过至少一帧）
```

## 本模块提供的 API
```
measure(ev, n=10) -> dict{gapMs, hz, minMs, maxMs, n}
settle_ms(ev)     -> int   # 建议的采样间隔（2 x 实测帧间隔，下限 600）
```
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

MEASURE_JS = """(()=>{return new Promise(function(res){
  const G=[]; let last=null, n=0;
  const tick=function(ts){
    if(last!==null) G.push(ts-last);
    last=ts; n++;
    if(n<=%d) requestAnimationFrame(tick);
    else res(JSON.stringify({gaps:G, n:n}));
  };
  requestAnimationFrame(tick);
});})()"""


def measure(ev, n=10):
    """实测 rAF 帧间隔（中位数）。返回 dict。"""
    r = ev(MEASURE_JS % n, 60)
    try:
        d = json.loads(r)
    except Exception:
        return {'gapMs': 300.0, 'hz': 3.33, 'minMs': None, 'maxMs': None,
                'n': 0, 'note': 'measure-failed, fallback 300ms'}
    gaps = sorted(g for g in (d.get('gaps') or []) if g > 0)
    if not gaps:
        return {'gapMs': 300.0, 'hz': 3.33, 'minMs': None, 'maxMs': None,
                'n': 0, 'note': 'no-gaps, fallback 300ms'}
    med = gaps[len(gaps) // 2]
    return {'gapMs': round(med, 1),
            'hz': round(1000.0 / med, 2) if med > 0 else None,
            'minMs': round(gaps[0], 1), 'maxMs': round(gaps[-1], 1),
            'n': len(gaps)}


def settle_ms(ev, floor=600):
    """建议的采样间隔：2 x 实测帧间隔，下限 floor。
    ⚠️ 判据（审核）：间隔必须跨过至少一帧，否则"连续 N 次相同"可能采到同一帧。"""
    m = measure(ev, 10)
    gap = m.get('gapMs') or 300.0
    return max(floor, int(gap * 2)), m


if __name__ == '__main__':
    print('本模块供探针 import 使用：')
    print('  from frame_rate import measure, settle_ms')
    print('  m = measure(ev)          # 实测帧间隔')
    print('  ms, m = settle_ms(ev)    # 建议采样间隔（>=600）')
    print('')
    print('判据（审核）：headless 下 rAF/ticker 约 3.3Hz（帧间隔 ~295ms）')
    print('  ⇒ 任何"连续 N 次相同/变化"的判据，间隔必须 >= 2 倍帧间隔')
