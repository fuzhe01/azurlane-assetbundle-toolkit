#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_para_range_effect.py — 量化「look 跟随 vs 游戏量程」的差异（**只读诊断，不是 PASS/FAIL 判据**）

## ⚠️ 2026-12-13 定位变更（audit-idlegate 指出）
本脚本**不再是一条判据**。原因：
```
look 跟随的夹紧范围**本来就该是 moc3 参数 min/max**（index.html:9039-9041 原始设计：
「Factor 是增益不是绝对值…再按该参数自己的 min/max 夹紧」），
而 `l2d_para_range`（游戏皮肤量程）是给 **FixedReactRange**（react 反应路径）用的。
两者是不同机制 ⇒ 「look 跟随超出 l2d_para_range」是**预期行为，不是缺陷**。
```
⇒ 本脚本的「合计越界参数数」**常态就是 20 上下**，不要拿它当回归判据。
   它的用途是：① 记录 look 跟随的实际幅度（对照 CubismLookParameter 增益 30/10/1）
             ② 若将来真的把 l2d_para_range 接到 react 路径，可用它验证 react 通道

## 原始用途（保留）
量化量程缺口的影响面（读页面 core 真值）

## 问题
真源 `FixedReactRange`（C# RVA 0x3B83D97）在 react 激活时把参数硬钳进 `[min,max]`。
我们没有量程数据、也没有钳制 ⇒ 这些参数可以超出游戏限制。

## 本探针（只读，DoD 6.5 真调用）
对若干个有量程的模型：
1. 加载页面、切 Live2D tab
2. 从 core 的参数表读出**受限参数**的实际取值（moc3 参数名 → index → value）
3. 打印 该参数当前值 vs 量程 [min,max]
4. 判定：当前值是否已在范围外（若在范围外 ⇒ 钳制确实会产生视觉差异）

## 输出
每个模型每个参数一行：模型 / 参数 / 当前值 / 量程 / 是否越界
"""
import json
import sys
import time
from collections import defaultdict

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

# 量程表
d = json.load(open(R + r'\inputs\azdata\azdata_ship_skin_template.json', encoding='utf-8'))
rows = d if isinstance(d, list) else list(d.values())
by_model = defaultdict(dict)
for r in rows:
    if isinstance(r, dict) and isinstance(r.get('l2d_para_range'), dict):
        for p, rng in r['l2d_para_range'].items():
            if isinstance(rng, list) and len(rng) == 2:
                by_model[r.get('painting')][p] = [float(rng[0]), float(rng[1])]

# 挑有 Live2D 目录的
import os
L2D = R + r'\Output\Live2D'
cands = [m for m in sorted(by_model) if os.path.isdir(os.path.join(L2D, m))]
# 优先挑量程参数多的（影响面大）
cands.sort(key=lambda m: -len(by_model[m]))
targets = cands[:4]

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

READ = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return JSON.stringify({err:'NO_MODEL'});
  var core=m.internalModel.coreModel;
  var out={vals:{}, lo:{}, hi:{}};
  var names=__NAMES__;
  for(var k=0;k<names.length;k++){
    var pn=names[k], idx=-1, v=null;
    try{ idx=core.getParameterIndex(pn); }catch(e){}
    out.vals[pn+'#idx']=idx;
    if(idx<0) continue;
    try{ v=core.getParameterValueByIndex(idx); }catch(e){}
    if(v!=null){ out.vals[pn]=+v.toFixed(4); out.lo[pn]=v; out.hi[pn]=v; }
  }
  return JSON.stringify(out);
})()"""


def main():
    print('候选模型（有量程 + 有 Live2D 目录）:', targets)
    total_out = 0
    for model in targets:
        pr = by_model[model]
        pg = cdp_helper.open_page(
            f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}', win=(1400, 900), tag='pr')
        try:
            time.sleep(13)
            for _ in range(30):
                if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                    break
                time.sleep(0.5)
            time.sleep(9)
            if '--negative' in sys.argv:
                # 阴性对照：把游戏量程表置空 ⇒ prange 回退 moc3 min/max ⇒ 应重新越界
                print('  [NEG] 清空 __l2ParaRange') 
                pg.ev('window.__l2ParaRange=null')
                pg.ev("(function(){try{window.__l2HudApiRef&&window.__l2HudApiRef.reset&&window.__l2HudApiRef.reset();}catch(e){}return 1})()")
                time.sleep(1)
            names_js = json.dumps(sorted(pr.keys()))
            rd = READ.replace('__NAMES__', names_js)
            # 这些参数（ParamAngleX/ParamEyeBallX…）**没有动作曲线**，
            # 是靠 **react**（鼠标位置）每帧驱动的 ⇒ 必须派发真实 mousemove 才会动。
            # 只播动作 + 静置采样 ⇒ 值恒 0（实测过）。
            # 🔴 2026-12-13 V17-d 修正：**必须回到 idle 组再采样**。
            #    理由（真源）：`FixedReactRange` 只在 react 激活时钳，而 react 的激活条件是
            #    `reactMotions[actionId]`，真源 `idleActions = {action2Id.idle}` ⇒ **只有 idle**。
            #    ⇒ 非 idle 组的参数由**动作曲线**驱动，游戏里同样不钳（Cubism 原生行为）。
            #    旧版播 main_2 后采样，测到的是动作曲线值 ⇒ 会误报越界（实测 16~19 条）。
            pg.ev("(function(){try{window.__l2play('idle');}catch(e){}return 1})()")
            time.sleep(2.0)
            wrap_js = ("(function(){var w=document.getElementById('l2wrap');"
                       "if(!w)return 'NOWRAP';var r=w.getBoundingClientRect();"
                       "return [Math.round(r.left+r.width*0.9),Math.round(r.top+r.height*0.1)];})()")
            move_js = ("(function(){var w=document.getElementById('l2wrap');"
                       "var mk=function(t){return new PointerEvent(t,{bubbles:true,cancelable:true,"
                       "clientX:__CX__,clientY:__CY__,pointerId:1,pointerType:'mouse',"
                       "isPrimary:true,button:0,buttons:0,width:1,height:1,pressure:0.5});};"
                       "w.dispatchEvent(mk('pointermove'));return 1;})()")
            agg = {}
            for _k in range(12):
                for (fx, fy) in ((0.9, 0.1), (0.1, 0.9), (0.5, 0.5), (0.85, 0.85)):
                    pos = pg.ev(wrap_js)
                    try:
                        cx, cy = pos[0], pos[1]
                    except Exception:
                        continue
                    pg.ev(move_js.replace('__CX__', str(cx)).replace('__CY__', str(cy)))
                    time.sleep(0.12)
                time.sleep(0.15)
                rr = pg.ev(rd)
                dd = json.loads(rr) if isinstance(rr, str) else rr
                if not isinstance(dd, dict) or dd.get('err'):
                    continue
                for pn, v in (dd.get('vals') or {}).items():
                    if pn.endswith('#idx'):
                        continue
                    if not isinstance(v, (int, float)):
                        continue
                    a = agg.setdefault(pn, {'lo': v, 'hi': v, 'cur': v})
                    a['lo'] = min(a['lo'], v); a['hi'] = max(a['hi'], v); a['cur'] = v
            data = {'vals': {k: v['cur'] for k, v in agg.items()},
                    'agg': agg}
            vals = data.get('vals') or {}
            agg_all = data.get('agg') or {}
            print(f'\n=== {model} ===')
            for pn, rng in sorted(pr.items()):
                a = agg_all.get(pn)
                if not a:
                    print(f'  {pn:20s} 量程={rng}  （该模型 moc3 无此参数）')
                    continue
                v = a['cur']
                out_of = (a['lo'] < rng[0]) or (a['hi'] > rng[1])
                if out_of:
                    total_out += 1
                print(f'  {pn:20s} 当前={v:<9} 采样区间=[{a["lo"]:.3f},{a["hi"]:.3f}] '
                      f'量程={rng}  {"⚠️ 越界" if out_of else "在范围内"}')
        finally:
            try:
                cdp_helper.release_page(pg)
            except Exception:
                pass
    print(f'\n合计越界参数数: {total_out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
