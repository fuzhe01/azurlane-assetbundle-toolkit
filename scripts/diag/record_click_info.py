#!/usr/bin/env python3
"""S616 让探针自己打出点击坐标与 pointerId，与我的复刻对比。

## 已知差异
```
我的复刻（repro_aersasi3_v2）：点击后 0.722 → 26.96 → 30 ✅
探针（interact_verify）：      点击后 -0.6359 恒定不变 ❌
⇒ 同样公式、同样 API，结果不同 ⇒ 差异在
   ① 点击坐标（探针的 g 可能不同，因为它在点击前做了 wheel/drag 测试，模型已缩放/平移）
   ② pointerId
   ③ 事件的 target（wrap vs window）
```
"""
import io
import hashlib
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S616' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """    const candG=[...new Set((S0.cand||[]).map(grpOf).filter(Boolean))];
    const e2={bubbles:true,cancelable:true,pointerId:10,
              clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2));
    window.dispatchEvent(new PointerEvent('pointerup',e2));"""

    NEW = """    const candG=[...new Set((S0.cand||[]).map(grpOf).filter(Boolean))];
    /* ═══ 🔴 S616 记录点击坐标与事件细节，供与外部复刻对比 ═══
       ## 已知差异（决定性）
       ```
       外部复刻（repro_aersasi3_v2，同一公式同一 API）：
           点击后 0.722 → 1.347 → **26.968 → 30** ✅
       探针 interact_verify：
           点击后 valTrace 25 次全是 **-0.6359**（恒定）❌
       ⇒ 同样公式却结果不同 ⇒ 必须记录实际的 g / rect / pointerId / 事件目标
       ``` */
    const _clickInfo={gx:+g.x.toFixed(1), gy:+g.y.toFixed(1),
                      rl:+rect.left.toFixed(1), rt:+rect.top.toFixed(1),
                      w:+rect.width.toFixed(1), h:+rect.height.toFixed(1),
                      cx:+(rect.left+g.x).toFixed(1), cy:+(rect.top+g.y).toFixed(1),
                      pid:10};
    out.headClick={click:_clickInfo};
    const e2={bubbles:true,cancelable:true,pointerId:10,
              clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2));
    window.dispatchEvent(new PointerEvent('pointerup',e2));"""

    if OLD not in t:
        print('FAIL: 点击锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 保留 click 信息
    OLD2 = """    const _geomPrev=(out.headClick&&out.headClick.geom)||null;
    const _driftPrev=(out.headClick&&out.headClick.drift)||null;"""
    NEW2 = """    const _geomPrev=(out.headClick&&out.headClick.geom)||null;
    const _driftPrev=(out.headClick&&out.headClick.drift)||null;
    const _clickPrev=(out.headClick&&out.headClick.click)||null;"""
    if OLD2 in t:
        t = t.replace(OLD2, NEW2, 1)
    OLD3 = """      geom:_geomPrev, drift:_driftPrev,
      want:candG"""
    NEW3 = """      geom:_geomPrev, drift:_driftPrev, click:_clickPrev,
      want:candG"""
    if OLD3 in t:
        t = t.replace(OLD3, NEW3, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())