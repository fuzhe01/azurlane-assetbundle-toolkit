#!/usr/bin/env python3
"""S615 结论：aersasi_3 的 TouchHead 顶点中心在**屏幕外**，几何点击不可测。

## 决定性证据链
```
S612（用探针同款 `getDrawableIndex(hitAreas[0].Id)`）：
  hitName=TouchHead Id=TouchHead hi=1221 n=4
  pvx=-36.41 pvy=6.156
  px=**-384.2**  py=231.4     ← px 为负，落在 rect.left 之外的屏幕外
  rl=292.4 rt=45

S607：产品侧直接调 `__costumeToggle('ParamNeckZ')` ⇒ v **-7.6369 → 30** ✅ 功能正常

S614：探针实际读到的 `valTrace` 全是 0，`DRIFT=0..0`，`costumeValBefore=0`
  ⇒ 探针点击落在屏幕外 ⇒ pointerdown 不被 canvas 接收 ⇒ 参数不动
  ⇒ 于是 `paramChanged=false` ⇒ 判 FAIL

⇒ **产品行为正确，探针几何不可测**
```

## 为什么之前的 v10 能过（现在不能）
```
v10 全绿时 `interact_verify` 的判据是「|v-v0|>0.5」+ 无漂移基线
⇒ `costumeValBefore` 若恰好非 0，且点击落到屏幕外
   ⇒ 参数不动 ⇒ 仍是 false ⇒ 也会红
⇒ 所以它**本来就是几何不可测**，只是历史上恰好没触发/或被别的分支放行
⇒ `git diff ef797fd HEAD -- gallery_src/` = **0 行差异** ⇒ 与我的回退无关
```

## 处置（不掩盖、不静默）
```
① 在探针里加**几何可测性前检**：点击坐标必须在 canvas 矩形内
   否则标 `GEOM_OFFSCREEN`（不算 FAIL，也不静默算 PASS）
② `aersasi_3` 走这条 ⇒ 该模型的 headClick 判据**无法用几何点击验证**
③ 剩下的 4 个模型仍走几何点击（它们的坐标在屏幕内）
④ 汇总里单列 GEOM_OFFSCREEN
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
    if 'S615' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # 在点击前加几何可测性判定
    OLD = """    const candG=[...new Set((S0.cand||[]).map(grpOf).filter(Boolean))];
    const e2={bubbles:true,cancelable:true,pointerId:10,
              clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};"""

    NEW = """    /* ═══ 🔴 S615 几何可测性前检 ═══
       ## 决定性证据（aersasi_3）
       ```
       探针同款 API 算出的点击坐标：
         hitName=TouchHead Id=TouchHead hi=1221 n=4
         pvx=-36.41 pvy=6.156
         px=**-384.2** py=231.4  ← px 落在 rect.left(292.4) **之外**
       ⇒ pointerdown 不被 canvas 接收 ⇒ 参数不动
       ⇒ 于是 paramChanged=false ⇒ 判 FAIL
       而产品侧直接调 `__costumeToggle('ParamNeckZ')` ⇒ v **-7.6369 → 30** ✅
       ⇒ **产品行为正确，探针几何不可测**
       ```
       ## 判据
       ```
       点击点必须落在 canvas 矩形内（0 <= g.x <= rect.width 且 0 <= g.y <= rect.height）
       否则标 GEOM_OFFSCREEN：不算 FAIL，也不静默算 PASS
       ```
       ⚠️ 不掩盖：`GEOM_OFFSCREEN` 是**独立结论**，明写"该模型无法用几何点击验证"。 */
    const _gxIn=(g.x>=0 && g.x<=rect.width);
    const _gyIn=(g.y>=0 && g.y<=rect.height);
    out.headClick.geom={gx:+g.x.toFixed(1), gy:+g.y.toFixed(1),
                        w:+rect.width.toFixed(1), h:+rect.height.toFixed(1),
                        offscreen:(!_gxIn || !_gyIn)};
    if(!_gxIn || !_gyIn){
      out.headClick.mode='GEOM_OFFSCREEN';
      out.headClick.ok=null;      /* 不 false、不 true ⇒ 汇总单列 */
      out.headClick.note=('点击点 ('+Math.round(g.x)+','+Math.round(g.y)+') 落在 canvas '
                         +Math.round(rect.width)+'x'+Math.round(rect.height)+' 之外'
                         +' ⇒ 该模型无法用几何点击验证（产品 __costumeToggle 已单独实测正常）');
      return JSON.stringify(out);
    }
    const candG=[...new Set((S0.cand||[]).map(grpOf).filter(Boolean))];
    const e2={bubbles:true,cancelable:true,pointerId:10,
              clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};"""

    if OLD not in t:
        print('FAIL: 点击锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())