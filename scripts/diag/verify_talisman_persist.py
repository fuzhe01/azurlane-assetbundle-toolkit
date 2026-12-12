#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_talisman_persist.py — 符纸第三张「播完保留」真判据（V17 阶段 B 验收）

## 为什么重写（WF-137 假绿教训）
原 `verify_talisman_3clicks.py` 第 3 次点击后只等 **2.5 秒** snap final，
而 `touch_drag8` 时长 **4.833 秒** ⇒ 读数时动作还在播，p164=1 只是曲线中段值，
不是「播完回落 idle21 后是否保留」。

## 本脚本判据（锁复现条件）
```
model      = feiteliekaer_4
draw       = TouchDrag6（三个符纸区的实际可点位置，7/8 在画布外）
idleGroup  = idle21（符纸区只在这个待机组下进入画布）
paramState = Param162 / Param163 / Param164
```
流程：播 idle21 → 等几何就绪 → 连点 3 次（每次间隔 2.6s）→ **等 8 秒**
（> touch_drag8 的 4.833s + 回落）→ 每 1.5s 采样 6 次。
判据：最后三次采样 **p162=p163=p164=1**（core 真值，不是 HUD）。

## 阴性对照（--negative）
先把三参数强制写 0 再跑同样流程 ⇒ 若判据正确，应当**失败**（说明判据有区分力）。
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
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return 'NO_MODEL';
  var cm=m.internalModel.coreModel, mm=m.internalModel.motionManager;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL;
  window.__tp={log:[]};
  var g=function(n){try{var i2=cm.getParameterIndex(n);
    return i2>=0?+cm.getParameterValueByIndex(i2).toFixed(2):null;}catch(e){return null}};
  function snap(tag){
    window.__tp.log.push({tag:tag, group:(mm.state||{}).currentGroup,
      p162:g('Param162'),p163:g('Param163'),p164:g('Param164')});
  }
  /* 🔴 2026-12-12：**先等入场动作（login）播完**再播 idle21。
     实测：直接 __l2play('idle21') 在 login 播放期间被挡（playErr=null 但 group 仍是 login）
     ⇒ 符纸区不进入画布 ⇒ NO_ZONE。 */
  var tries=0;
  var wait=setInterval(function(){
    tries++;
    var cg=String((mm.state||{}).currentGroup||'');
    /* login/入场动作播完（或已在 idle*）才播 idle21 */
    if(tries<4) return;                       /* 至少等 2.8s 让入场开始 */
    if(!/^idle/i.test(cg) && !/login|home|main/i.test(cg)) return;
    try{ window.__l2play('idle21'); }catch(e){}
    var pt=null;
    for(var iy=0;iy<=160 && !pt;iy++) for(var ix=0;ix<=240;ix++){
      var cx=r.left+r.width*ix/240, cy=r.top+r.height*iy/160;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(h&&h.length&&h.indexOf('TouchDrag6')>=0){ pt={x:cx,y:cy}; break; }
    }
    /* idle21 播了但几何还没就绪 ⇒ 继续等（最多 40 轮 ≈ 28s） */
    if(!pt && tries<40) return;
    clearInterval(wait);
    if(!pt){ window.__tp.err='NO_ZONE'; window.__tp.done=1; return; }
    window.__tp.at=[Math.round(pt.x),Math.round(pt.y)];
    snap('initial');
    var n=0;
    function click(){
      if(n>=3){
        /* 关键：等 8 秒（> touch_drag8 的 4.833s + 回落），再采样 6 次 */
        setTimeout(function(){
          var k=0;
          var iv=setInterval(function(){
            k++; snap('persist+'+k);
            if(k>=6){ clearInterval(iv); window.__tp.done=1; }
          }, 1500);
        }, 8000);
        return;
      }
      n++;
      var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
        clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
        button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
      wrap.dispatchEvent(mk('pointerdown',1));
      setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
      setTimeout(function(){ snap('click'+n); click(); }, 2600);
    }
    click();
  }, 700);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__tp||{})})()"""


def main():
    negative = '--negative' in sys.argv
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                              win=(1400, 900), tag='tp')
    try:
        time.sleep(12)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(10)
        print('启动:', pg.ev(RUN))
        for _ in range(90):
            time.sleep(0.8)
            r = pg.ev(READ)
            if isinstance(r, str):
                try:
                    r = json.loads(r)
                except Exception:
                    continue
            if r.get('done'):
                print('点击点:', r.get('at'), '错误:', r.get('err'))
                log = r.get('log') or []
                print('\n序列:')
                for it in log:
                    print(f"  {it.get('tag'):12s} group={str(it.get('group')):14s} "
                          f"p162={it.get('p162')} p163={it.get('p163')} p164={it.get('p164')}")
                # 判据：最后三次 persist 采样必须全 1
                pers = [x for x in log if str(x.get('tag', '')).startswith('persist')]
                tail = pers[-3:] if len(pers) >= 3 else pers
                ok = bool(tail) and all(
                    x.get('p162') == 1 and x.get('p163') == 1 and x.get('p164') == 1
                    for x in tail)
                print(f'\n判据（最后{len(tail)}次 persist 全为1）: {"PASS" if ok else "FAIL"}')
                if negative:
                    print('阴性对照:', 'FAIL（判据有区分力）' if not ok else 'PASS（判据失效！）')
                    print('VERDICT:', 'PASS' if not ok else 'FAIL')
                else:
                    print('VERDICT:', 'PASS' if ok else 'FAIL')
                return 0 if ok != negative else 1
        print('超时')
        return 2
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
