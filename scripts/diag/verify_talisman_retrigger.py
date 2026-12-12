#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_talisman_retrigger.py — 符纸第三张「快速点击可打断重播」验证（真判据）

## 用户目视结论（2026-12-12）
> 我们的画廊**原本未实现**符纸重播；游戏里可以快速点击该判定区打断并重播。

## 真源依据
`live2ddrag.lua:1417-1420`：
```lua
if actionTrigger.focus == 1 and l2dIsPlaying then
    if l2dPlayActionName == actionTrigger.action then
        clickTriggerTime = now + 0.1   -- 正在播同一动作 ⇒ 允许重播
```
数据：`feiteliekaer_4/TouchDrag8` 有 `focus=1, down=1`（6/7 没有）。

## 判据（唯一可靠：库的 queueEntry 起点是否重置）
`mm.startMotion` 在播放中会被库 `MotionState.reserve()` 拒绝
（`if (group===currentGroup && index===currentIndex) return false`），
但**调用计数仍会增加** ⇒ 数调用次数是假判据（之前就 PASS 过）。

真判据：读 `mm.queueManager._motions[0]._startTimeSeconds`
- 重播成功 ⇒ `_startTimeSeconds` **跳到新的值**（≈ 当前 userTime）
- 未重播   ⇒ 保持不变

## 阴性对照
把该行 `focus` 临时改 0（字节备份还原）⇒ 不应重播 ⇒ `_startTimeSeconds` 不变。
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
  var mm=m.internalModel.motionManager;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL;
  window.__rt={log:[]};
  function q0(){
    try{ var arr=mm.queueManager._motions||[]; var e=arr[0];
      return e? {st:e._startTimeSeconds, end:e._endTimeSeconds} : null; }catch(e){ return null; }
  }
  function snap(tag){
    var q=q0();
    window.__rt.log.push({tag:tag, group:(mm.state||{}).currentGroup,
      st:(q&&q.st!=null)?+q.st.toFixed(4):null,
      end:(q&&q.end!=null)?+q.end.toFixed(4):null,
      rp:window.__l2ReplayN||0,
      fr:window.__l2ForceReplay||null});
  }
  var tries=0;
  var wait=setInterval(function(){
    tries++;
    var cg=String((mm.state||{}).currentGroup||'');
    if(tries<4) return;
    /* 入场动作播完才允许播 idle21 */
    if(!/^idle/i.test(cg) && !/login|home|main/i.test(cg)) return;
    /* 🔴 2026-12-12（audit-talisman-replay 观察）：原来每轮都重播 idle21 且立即扫点位
       ⇒ 首次常报 NO_ZONE（实测 idle 期命中只有 TouchDrag19/20/21/TouchHead/...，
       idle21 生效后才有 TouchDrag6）。
       ⚠️ 修法二（当日再修）：「只播一次 + 等 group 严格等于 idle21」会**卡死**——
          idle21 播完会回落，整轮都可能错过（实测超时）。
       ⇒ 修法三（采用）：**每轮都重播 idle21**（抗回落），扫点位**不要求 group 已是 idle21**
          —— 扫到 TouchDrag6 即可（它会随「当前可见的那张」移动）。 */
    try{ window.__l2play('idle21'); }catch(e){}
    var pt=null;
    for(var iy=0;iy<=160 && !pt;iy++) for(var ix=0;ix<=240;ix++){
      var cx=r.left+r.width*ix/240, cy=r.top+r.height*iy/160;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(h&&h.length&&h.indexOf('TouchDrag6')>=0){ pt={x:cx,y:cy}; break; }
    }
    if(!pt && tries<80) return;   /* 80 轮 x 700ms = 56s，覆盖 idle21 播完回落 */
    clearInterval(wait);
    if(!pt){ window.__rt.err='NO_ZONE'; window.__rt.done=1; return; }
    window.__rt.at=[Math.round(pt.x),Math.round(pt.y)];
    var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
      clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
      button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
    function click(cb){ wrap.dispatchEvent(mk('pointerdown',1));
      setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); if(cb) setTimeout(cb,150); },50); }
    snap('initial');
    var n=0;
    function step(){
      if(n>=3){ afterThird(); return; }
      n++; click(function(){ snap('click'+n); setTimeout(step,2500); });
    }
    function afterThird(){
      /* touch_drag8 播放中（约 +0.8s，远小于 4.833s） */
      setTimeout(function(){
        snap('during8');
        window.__rt.stBefore=q0()?q0().st:null;
        /* 快速连点 2 次（间隔 400ms） */
        click(function(){
          snap('rt1');
          setTimeout(function(){
            click(function(){
              snap('rt2');
              setTimeout(function(){ snap('final'); window.__rt.done=1; }, 900);
            });
          }, 400);
        });
      }, 800);
    }
    step();
  }, 700);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__rt||{})})()"""


def _kill_stale():
    """跑之前清掉上一轮遗留的 headless Edge。

    实测（2026-12-12）：残留进程会让本脚本偶发 `ConnectionResetError`（浏览器被抢占 /
    端口冲突），表现为**随机 exit=1** —— 不是产品缺陷，是**探针之间的环境干扰**。
    AGENTS.md「收尾固定跑一次残留自检」的要求，这里内建到脚本自身。
    """
    try:
        import subprocess
        cmd = (
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
            "Where-Object { $_.CommandLine -match 'azdiag' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        return subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                              capture_output=True, text=True, timeout=30).returncode
    except Exception:
        return -1


def main():
    _kill_stale()
    time.sleep(3)
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                              win=(1400, 900), tag='rt4')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(10)
        print('启动:', pg.ev(RUN))
        for _ in range(60):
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
                print('\n序列（st=_startTimeSeconds, rp=重播计数）：')
                for it in log:
                    print(f"  {it.get('tag'):10s} group={str(it.get('group')):14s} "
                          f"st={it.get('st')} end={it.get('end')} rp={it.get('rp')}")
                # 判据：during8 之后 st 必须变化（重置）
                st_during = next((x.get('st') for x in log if x.get('tag') == 'during8'), None)
                st_after = next((x.get('st') for x in log if x.get('tag') == 'rt2'), None)
                rp = (log[-1].get('rp') or 0) if log else 0
                changed = (st_during is not None and st_after is not None
                           and abs(st_after - st_during) > 1e-6)
                print(f'\n判据（during8 → rt2 的 _startTimeSeconds 重置）: '
                      f'{"PASS(重播)" if changed else "FAIL(未重播)"} '
                      f'{st_during} → {st_after}  replayN={rp}')
                print('VERDICT:', 'PASS' if changed else 'FAIL')
                return 0 if changed else 1
        print('超时'); return 2
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
