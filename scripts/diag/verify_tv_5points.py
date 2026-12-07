"""第5条 - 7【核心】：电视换台 5 个数据点自动复现（用户三次澄清的最终版）。

## ⚠️⚠️ L/R 映射以**真源**为准（2026-12-08 审核纠正，我此前接反了）
真源 `sharecfg/ship_l2d.lua:195968-195984`（id 40314396 / touch_drag27）原文：
```lua
change = {
    { 1, {"TouchDrag23"},  1 },   -- 23 → p +1
    { 1, {"TouchDrag24"}, -1 }    -- 24 → p -1
}
```
真源 `:196025-196053`（id 40314397 / touch_drag26 / 累计值）：
```lua
change = {
    { 1, {"TouchDrag23"},  1 },   -- 23 → 累计 +1
    { 1, {"TouchDrag24"},  1 },   -- 24 → 累计 +1   ← 两个都 +1
    { 2, {"TouchIdle2","TouchIdle5","TouchIdle8","TouchIdle12"}, 0 }
}
```
⇒ **`TouchDrag23` 是「右」（p+1），`TouchDrag24` 是「左」（p-1）**。
   （用户模型：右切 p+1、左切 p-1 ⇒ 23=右、24=左）
   我上一版写成 `L='TouchDrag23'`，方向接反 ⇒ 5 点全 FAIL。审核反转后重跑 5/5 PASS。

## 用户模型
两个**完全独立**的量：
  a) **累计值** `touch_drag26`（[0,5]）：左点 +1、右点也 +1，与画面变没变无关。
  b) **画面位置 p** `touch_drag27`：右切 p+1、左切 p-1，**p 有下限 0 并被 clamp**；
     显示画面 = p mod 3 + 1。初始 p=0。

## 5 个必须复现的数据点
```
① 初始         ：p=0  画面=1  累计=0
② 左切 1 次    ：p=0（钳） 画面=1  累计=1
③ 再左切       ：p=0  画面=1  累计=2
④ 初始右切 3 次：p=3  画面=1  累计=3      画面序列 1→2→3→1
⑤ 此时左切     ：p=2  画面=3  累计=4
```
⚠️ **「画面(推算)」列是算术推算（`p%3+1`），不是实测**，理由见下：
`verify_p_drives_tv.py`（先冻结动作/眨眼/呼吸/物理，再扫 p 并做**可逆性检验**）实测：
```
基线 4 次采样噪声 = 0 个参数
p=0 → 24 个电视参数全部 == 基线
p=1 → 只有 touch_drag27 = 1，其余电视参数不变
p=2 → 只有 touch_drag27 = 2
p=3 → 只有 touch_drag27 = 3
p=0 → 完全回到基线（可逆性 PASS）
⇒ p **只改自己**。24 个电视参数（Param20 电视层级 / Param39 电视透视 /
  Param50-51 电视信号 / Param53/68 电视雪花 / Param54-56 电视 XYZ …）
  一个都不跟着 p 动。
```

⚠️ **真实点击路径不可达**：`TouchDrag23` / `TouchDrag24` 的 drawable 顶点是
`x=[0.3, 14.3]  y=[694.3, 702.6]`，而 Cubism 画布高只有 **20**
⇒ 两个判定区都在画布外，**真人点不到**。
本脚本的 5/5 PASS 全部经由 `__l2ListenerApply(2, …)` 注入，
验证的是 **listener 层**（真源 `ON_ACTION_DRAG_CLICK = 2` 通道），不是「鼠标能点中」。

⚠️ **不要拿 `Param15` 当画面开关**：它的官方中文名是 **「嘴巴切换」**，
驱动的那 21 个 drawable 是**嘴型互斥组**，与电视无关（我此前犯过这个错，见 WF-83）。
电视相关参数请用 `l2d_runtime_meta.json[KEY].params` 按中文名筛（24 个，见
`diff_l2d_full_9_tv_params.py`）。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

# 重置两个量到 0
# ⚠️ 只写 core 不够：listener 的相对增量基准取自持久表 `__l2DragTarget`（或 core 现值），
#    不清持久表的话下一次点击会在旧基准上累加，导致「重置后右切 3 次」的累计值从 3 变成 6。
RESET = r"""(function(){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var a=c.getParameterIndex('touch_drag26'), b=c.getParameterIndex('touch_drag27');
    // 先清所有可能的基准
    try{ if(window.__l2DragTarget){
      window.__l2DragTarget['touch_drag26']=0;
      window.__l2DragTarget['touch_drag27']=0;
    } }catch(e){}
    try{ if(typeof window.__l2ParamExecClear==='function') window.__l2ParamExecClear(); }catch(e){}
    if(a>=0) c.setParameterValueByIndex(a,0);
    if(b>=0) c.setParameterValueByIndex(b,0);
    c.update();
    return JSON.stringify({v26:+c.getParameterValueByIndex(a).toFixed(2),
      v27:+c.getParameterValueByIndex(b).toFixed(2),
      dt: window.__l2DragTarget?JSON.stringify(
        {a:window.__l2DragTarget['touch_drag26'],
         b:window.__l2DragTarget['touch_drag27']}):null});
  }catch(e){ return 'ERR:'+e; }
})()"""

READ = r"""(function(){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var a=c.getParameterIndex('touch_drag26'), b=c.getParameterIndex('touch_drag27');
    return JSON.stringify({v26:+c.getParameterValueByIndex(a).toFixed(2),
      v27:+c.getParameterValueByIndex(b).toFixed(2)});
  }catch(e){ return 'ERR:'+e; }
})()"""

CLICK = r"""(function(which){
  try{
    // 真源 ship_l2d.lua:195968-195984 → TouchDrag23 = p+1（右），TouchDrag24 = p-1（左）
    var name = which==='L' ? 'TouchDrag24' : 'TouchDrag23';
    if(typeof window.__l2ListenerApply!=='function') return JSON.stringify({err:'NO_API'});
    var r=window.__l2ListenerApply(2,{draw:name, actionName:null, idle:null});
    return JSON.stringify({ret:!!r, draw:name});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})"""


def read(pg):
    d = json.loads(pg.ev(READ))
    return d.get('v26'), d.get('v27')


def click(pg, which):
    pg.ev(CLICK + f"('{which}')")
    time.sleep(0.35)


def pic_of(p):
    """画面 = p mod 3 + 1（用户模型）。"""
    if p is None:
        return None
    return int(round(p)) % 3 + 1


ok = True
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='tv5')
try:
    time.sleep(9)
    # ★ URL 的 &tab=live2d 不生效（页面会自己选 tab），必须显式点
    for _ in range(40):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO_TABS';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
              if(c.classList.contains('on')) return 'ALREADY';
              c.click(); return 'CLICKED';
            }
          }
          return 'NO_TAB';
        })()""")
        s = str(r).strip().strip('"')
        if s in ('CLICKED', 'ALREADY', 'NO_TAB'):
            break
        time.sleep(0.5)
    # 等 __l2ModelRef 可用
    for _ in range(90):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(4)
    # 硬校验：出口存在
    chk = pg.ev("(function(){return typeof window.__l2ModelRef;})()")
    print(f'__l2ModelRef: {chk}')
    if str(chk).strip().strip('"') != 'function':
        print('❌ Live2D 未加载，无法验收')
        sys.exit(1)

    print('=' * 78)
    print('电视换台 5 个数据点自动复现（用户三次澄清的最终版）')
    print('=' * 78)

    # ---- ① 初始 ----
    print('\n① 初始状态')
    print('  reset:', pg.ev(RESET))
    v26, v27 = read(pg)
    p1 = (abs(v26) < 0.05 and abs(v27) < 0.05)
    print(f'  累计={v26}  p={v27}  画面(推算)={pic_of(v27)}')
    print(f"  [{'PASS' if p1 else 'FAIL'}] 期望 累计=0 p=0 画面=1")
    if not p1:
        ok = False

    # ---- ② 左切 1 次 ----
    print('\n② 左切 1 次（真源 24 = 左，p-1）')
    click(pg, 'L')
    v26, v27 = read(pg)
    expect_pic = pic_of(v27)
    p2 = (abs(v26 - 1) < 0.05 and abs(v27) < 0.05 and expect_pic == 1)
    print(f'  累计={v26}  p={v27}  画面(推算)={expect_pic}')
    print(f"  [{'PASS' if p2 else 'FAIL'}] 期望 累计=1 p=0（被钳） 画面=1")
    if not p2:
        ok = False

    # ---- ③ 再左切 ----
    print('\n③ 再左切 1 次')
    click(pg, 'L')
    v26, v27 = read(pg)
    p3 = (abs(v26 - 2) < 0.05 and abs(v27) < 0.05)
    print(f'  累计={v26}  p={v27}  画面(推算)={pic_of(v27)}')
    print(f"  [{'PASS' if p3 else 'FAIL'}] 期望 累计=2 p=0 画面=1（累计=1 时左切仍无效）")
    if not p3:
        ok = False

    # ---- ④ 初始右切 3 次 ----
    print('\n④ 重置后右切 3 次（真源 23 = 右，p+1）')
    pg.ev(RESET)
    seq = []
    for i in range(3):
        click(pg, 'R')
        a, b = read(pg)
        seq.append((a, b, pic_of(b)))
        print(f'    第{i+1}次: 累计={a} p={b} 画面(推算)={pic_of(b)}')
    a, b = read(pg)
    p4 = (abs(a - 3) < 0.05 and abs(b - 3) < 0.05 and pic_of(b) == 1)
    print(f'  [{"PASS" if p4 else "FAIL"}] 期望 累计=3 p=3 画面=1（3 mod 3 + 1）')
    if not p4:
        ok = False
    # 画面序列应为 1→2→3→1
    pics = [1] + [s[2] for s in seq]
    seq_ok = pics == [1, 2, 3, 1]
    print(f'  画面序列: {pics}  [{"PASS" if seq_ok else "FAIL"}] 期望 [1,2,3,1]')
    if not seq_ok:
        ok = False

    # ---- ⑤ 此时左切 ----
    print('\n⑤ 此时左切 1 次')
    click(pg, 'L')
    v26, v27 = read(pg)
    p5 = (abs(v26 - 4) < 0.05 and abs(v27 - 2) < 0.05 and pic_of(v27) == 3)
    print(f'  累计={v26}  p={v27}  画面(推算)={pic_of(v27)}')
    print(f"  [{'PASS' if p5 else 'FAIL'}] 期望 累计=4 p=2 画面=3（画面显示 1 但可回退到 3）")
    if not p5:
        ok = False

    print()
    print('=' * 78)
    print('结论:', 'PASS — 5 个数据点全部精确复现' if ok else 'FAIL(见上)')
    print('=' * 78)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

sys.exit(0 if ok else 1)
