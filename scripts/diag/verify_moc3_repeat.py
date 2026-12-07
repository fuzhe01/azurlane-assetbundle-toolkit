"""验证 moc3 `repeat` 标志的真实语义（判据已按实测结论修正）。

## ⚠️ 判据修正（2026-12-08 审核实测后）
原版期望「写 4 环绕回 0」，实测是「写 4 读回 3」——**这不是画廊 bug，是这个 runtime 的真实语义**：
```
set:  0→0  1→1  2→2  3→3  4→3  5→3  6→3  7→3
addParameterValueByIndex(+1) from 2: 2 → 3 → 3 → 3    ← 连 add 都是钳制
直接写底层 c._parameterValues[i]=5 → update() 后仍读 5  ← 钳制在 update() 的 clamp 阶段
c._parameterRepeats 字段实测不存在（'no-field'）
```
⇒ **pixi-live2d-display + Cubism core 4 写参数只做 clamp、不做 wrap**。
`repeat:true` 仍是 moc3 文件里的事实（数据层），但本 runtime 不消费它。

## 因此本探针的正确判据
R1 `touch_drag27`（数据层 repeat=true）写 4 ⇒ 读回 **3**（钳制）
R2 `touch_drag26`（repeat=false）写 6 ⇒ 读回 **5**（钳制）
R3 断言数据层确实标了 repeat（`moc3_param_ranges.json`），记录「数据层有、runtime 不消费」

## 若将来要「画面环绕」这个行为
必须在前端写参数**之前**自己做 `%`（`v = min + (v-min) % (max-min)`），
届时 R1 才应改回「写 4 读回 0」。
"""
import json
import os
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

WRITE_READ = r"""(function(pid, val){
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    var core=m.internalModel.coreModel;
    var i=core.getParameterIndex(pid);
    if(i<0) return JSON.stringify({err:'NO_PARAM'});
    core.setParameterValueByIndex(i, val);
    core.update();
    return JSON.stringify({write:val, read:+core.getParameterValueByIndex(i).toFixed(3)});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})"""


def wr(pg, pid, val):
    r = pg.ev(WRITE_READ + '(' + json.dumps(pid) + ',' + str(val) + ')')
    try:
        return json.loads(r)
    except Exception:
        return {'err': str(r)[:120]}


ok = True

# R3 先看数据层事实
print('=== R3 数据层 repeat 标志 ===')
rng_p = os.path.join(R, 'Output', 'gallery_v2', 'moc3_param_ranges.json')
rep27 = rep26 = None
if os.path.isfile(rng_p):
    d = json.load(open(rng_p, encoding='utf-8')).get('feiteliekaer_4') or {}
    rep27 = (d.get('touch_drag27') or {}).get('repeat')
    rep26 = (d.get('touch_drag26') or {}).get('repeat')
    print(f'  touch_drag27 repeat={rep27}  touch_drag26 repeat={rep26}')
r3 = (rep27 is True and rep26 is False)
print(f"  [{'PASS' if r3 else 'FAIL'}] R3 数据层：27 标 repeat=True、26 标 False")
if not r3:
    ok = False

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='repeat2')
try:
    for _ in range(80):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(3)

    print()
    print('=== R1 touch_drag27  range=[0,3]  repeat=True(数据层) ===')
    for w in (0, 1, 2, 3, 4, 5):
        d = wr(pg, 'touch_drag27', w)
        print(f'  写 {w:>2} → 读回 {d.get("read", d.get("err"))}')
    r3v = wr(pg, 'touch_drag27', 3).get('read')
    r4v = wr(pg, 'touch_drag27', 4).get('read')
    print()
    print(f'  写3读回={r3v}   写4读回={r4v}')
    # 修正后的判据：写 4 被**钳制**在 3（不是环绕）
    p1 = (r3v is not None and r4v is not None
          and abs(r3v - 3) < 0.01 and abs(r4v - 3) < 0.01)
    print(f"  [{'PASS' if p1 else 'FAIL'}] R1 写 4 被钳在 3（runtime 不 wrap）")
    if not p1:
        ok = False

    print()
    print('=== R2 touch_drag26  range=[0,5]  repeat=False ===')
    for w in (4, 5, 6):
        d = wr(pg, 'touch_drag26', w)
        print(f'  写 {w:>2} → 读回 {d.get("read", d.get("err"))}')
    r6 = wr(pg, 'touch_drag26', 6).get('read')
    p2 = (r6 is not None and abs(r6 - 5) < 0.01)
    print(f'  写6读回={r6}')
    print(f"  [{'PASS' if p2 else 'FAIL'}] R2 写 6 被钳在 5")
    if not p2:
        ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
print('注：本探针记录「数据层标了 repeat，但 pixi+Cubism core4 runtime 只 clamp 不 wrap」。')
sys.exit(0 if ok else 1)