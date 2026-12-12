#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_707_drag_writes_param.py — 判 `live2ddrag.lua:707` 是死代码还是丢寄存器

## 争议
`:693 slot1 = nil`、`:706 if slot1 then` 字面恒假 ⇒ `:707 setTargetValue` 永不执行。
但 `offsetDragX/Y` 全部 16 处用途中**写进 parameterTargetValue 的是 0 处**；
`offset` 非零 401 行、带 relation.map 仅 1 行 ⇒ 若真死，400 行拖动行主参数全程 0 写入。

## 本探针判据（活体拖动，读载荷）
```
model      = 命令行 --model（默认 aerbien_3）
draw       = 命令行 --draw（默认 TouchDrag1，offset_y=-40）
param      = 该行的 param（从 map 读）
```
流程：定位该区屏幕点 → pointerdown → **多次 pointermove（模拟真实拖动）** → 读
`core.getParameterValueById(param)` 的**前后差** → pointerup。
判据：拖动后参数值**变化**（不是 0 到 0）⇒ `:707` 语义真实存在（丢寄存器）。

## 阴性对照（--negative）
把该行 offset 临时改 0（由外部脚本改 map 后重跑），再拖 ⇒ 参数不应变化。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

RUN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'NO_MODEL';
  var cm=m.internalModel.coreModel, mm=m.internalModel.motionManager;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL;
  var DRAW=__DRAW__, PARAM=__PARAM__;
  window.__p707={log:[]};
  var g=function(n){try{var i2=cm.getParameterIndex(n);
    return i2>=0?+cm.getParameterValueByIndex(i2).toFixed(4):null;}catch(e){return null}};
  function snap(tag){ window.__p707.log.push({tag:tag, group:(mm.state||{}).currentGroup,
    v:g(PARAM)}); }
  var tries=0;
  var wait=setInterval(function(){
    tries++;
    var pt=null;
    for(var iy=0;iy<=120 && !pt;iy++) for(var ix=0;ix<=180;ix++){
      var cx=r.left+r.width*ix/180, cy=r.top+r.height*iy/120;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(h&&h.length&&h.indexOf(DRAW)>=0){ pt={x:cx,y:cy}; break; }
    }
    if(!pt && tries<25) return;
    clearInterval(wait);
    if(!pt){ window.__p707.err='NO_ZONE'; window.__p707.done=1; return; }
    window.__p707.at=[Math.round(pt.x),Math.round(pt.y)];
    snap('before');
    var mk=function(t,x,y,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
      clientX:x,clientY:y,pointerId:1,pointerType:'mouse',isPrimary:true,
      button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
    /* 🔴 真实拖动：按下 → **逐步**沿 y 移动，每 20px 采样一次。
       判据不是「变了没」（有 react_pos 等基础噪声，实测阴性也有 0.2566），
       而是「**随拖动距离单调递增**」——只有 offset 写参数才有这种线性关系。
       真源 `:699 offsetDragX = offsetDragTargetX + (dx)/offsetX`
       ⇒ 每 20px 的增量恒定 = 20/|offset|。 */
    wrap.dispatchEvent(mk('pointerdown',pt.x,pt.y,1));
    var si=0;
    var mv=setInterval(function(){
      si++;
      if(si>8){
        clearInterval(mv);
        snap('dragged');
        wrap.dispatchEvent(mk('pointerup',pt.x,pt.y-160,0));
        setTimeout(function(){ snap('after-up'); window.__p707.done=1; }, 600);
        return;
      }
      var yy=pt.y-si*20;
      wrap.dispatchEvent(mk('pointermove',pt.x,yy,1));
      snap('step'+si+'_y'+(si*20));
    }, 150);
  }, 600);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__p707||{})})()"""


def main():
    model = 'aerbien_3'
    draw = 'TouchDrag1'
    for i, a in enumerate(sys.argv):
        if a == '--model' and i + 1 < len(sys.argv):
            model = sys.argv[i + 1]
        if a == '--draw' and i + 1 < len(sys.argv):
            draw = sys.argv[i + 1]
    mp = json.load(open(R + r'\Output\gallery_v2\ship_l2d_map.json', encoding='utf-8'))
    rows = mp.get(model) or []
    row = next((x for x in rows if isinstance(x, dict) and x.get('draw') == draw), None)
    if not row:
        print('找不到该 draw 行'); return 2
    param = row.get('param')
    if not param:
        print('该行无 param'); return 2
    print(f'目标: {model}/{draw} param={param} offset_x={row.get("offset_x")} offset_y={row.get("offset_y")}')
    run_js = RUN.replace('__DRAW__', json.dumps(draw)).replace('__PARAM__', json.dumps(param))
    pg = cdp_helper.open_page(
        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}', win=(1400, 900), tag='p707')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(10)
        print('启动:', pg.ev(run_js))
        for _ in range(40):
            time.sleep(0.7)
            r = pg.ev(READ)
            if isinstance(r, str):
                try:
                    r = json.loads(r)
                except Exception:
                    continue
            if r.get('done'):
                print('区屏幕点:', r.get('at'), '错误:', r.get('err'))
                log = r.get('log') or []
                for it in log:
                    print(f"  {it.get('tag'):10s} group={str(it.get('group')):14s} {param}={it.get('v')}")
                bef = next((x.get('v') for x in log if x.get('tag') == 'before'), None)
                steps = [x.get('v') for x in log if str(x.get('tag', '')).startswith('step')]
                # 判据：step 序列**单调**且总变化显著（> 基础噪声 0.5）
                mono = len(steps) >= 4 and all(
                    steps[i] is not None and steps[i + 1] is not None
                    and abs(steps[i + 1]) >= abs(steps[i]) - 1e-6
                    for i in range(len(steps) - 1))
                total = (abs(steps[-1] - bef) if (steps and steps[-1] is not None and bef is not None) else 0)
                ok = mono and total > 0.5
                print(f'\n判据（step 单调递增 且 总变化>0.5）: {"PASS" if ok else "FAIL"} '
                      f'mono={mono} total={total:.4f}')
                print('VERDICT:', 'PASS' if ok else 'FAIL')
                return 0 if ok else 1
        print('超时'); return 2
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
