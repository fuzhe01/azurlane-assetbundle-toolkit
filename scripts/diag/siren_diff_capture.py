#!/usr/bin/env python3
"""记录 SIREN「差分」面板变化并对比拖动前后。

一次运行完成：连 SIREN → 选 ougen_8 → 装探针 → 记录 3s 基线 →
提示用户拖动 → 等待用户按回车 → 记录拖动 → 输出参数变化对比。

拖动期间**新变化**的参数 = 可能与分屏相关；idle 自身曲线变化作基线排除。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper
from siren_debug import FIND_APP, SELECT, FIND_CTX

BASE = 'http://127.0.0.1:5180/'
OUT = os.path.join(ROOT, '.diag', 'siren_diff_trace.json')

INSTALL = r"""
(function(){
  try{
    var ctx=window.__sirenCtx;
    if(!ctx||!ctx.model||!ctx.model.internalModel) return JSON.stringify({err:'NO_CTX'});
    var core=ctx.model.internalModel.coreModel;
    if(window.__dfOn) return JSON.stringify({already:true, n:window.__dfFrames.length});
    window.__dfFrames=[]; window.__dfOn=true; window.__dfRec=false;
    var orig=core.update.bind(core);
    var n=core.getParameterCount();
    core.update=function(){
      var r=orig.apply(this,arguments);
      try{
        if(window.__dfRec && window.__dfFrames.length<3000){
          var v={};
          for(var i=0;i<n;i++){
            var id=core.getParameterId?core.getParameterId(i):null;
            var nm=id&&id.getString?id.getString():String(i);
            v[nm]=+core.getParameterValueByIndex(i).toFixed(3);
          }
          window.__dfFrames.push({t:Math.round(performance.now()),v:v});
        }
      }catch(e){}
      return r;
    };
    return JSON.stringify({ok:true, params:n});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

DIFF_TEXT = r"""
(function(){
  try{
    var out=[];
    var els=document.querySelectorAll('div,span,section');
    for(var i=0;i<els.length;i++){
      var t=(els[i].textContent||'').trim();
      if(t.indexOf('差分')>=0 && t.length<900 && els[i].children.length<12){
        out.push(t.slice(0,700));
      }
    }
    return JSON.stringify(out.slice(0,3));
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""


def snapshot(pg, label):
    pg.ev('window.__dfRec=true')
    time.sleep(3)
    pg.ev('window.__dfRec=false')
    n = int(pg.ev("String(window.__dfFrames.length)") or 0)
    data = pg.ev("JSON.stringify(window.__dfFrames)")
    pg.ev('window.__dfFrames=[]')
    frames = json.loads(data or '[]')
    print('%s: %d 帧' % (label, n))
    return frames


def diff(frames):
    if not frames:
        return {}
    first, last = frames[0]['v'], frames[-1]['v']
    out = {}
    for k in set(first) | set(last):
        a, b = first.get(k, 0), last.get(k, 0)
        if abs(a - b) > 1e-3:
            out[k] = [a, b, round(b - a, 3)]
    return out


def main():
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',
                              win=(1400, 900), tag='diffcap')
    pg.cmd('Page.enable')
    pg.cmd('Page.navigate', {'url': BASE})
    time.sleep(10)
    print('页面:', pg.ev('document.title'))
    pg.ev(FIND_APP)
    print('选模型:', pg.ev(SELECT % {'name': json.dumps('ougen_8')}))
    time.sleep(6)
    pg.ev(FIND_CTX)
    print('装探针:', pg.ev(INSTALL))
    print('差分面板:', pg.ev(DIFF_TEXT))

    print('\n>>> 正在记录【基线】（不操作 3 秒）...')
    base_frames = snapshot(pg, '基线')
    base = diff(base_frames)
    print('基线变化的参数数:', len(base))
    for k, v in sorted(base.items(), key=lambda x: -abs(x[1][2]))[:12]:
        print('  %-16s %s → %s (Δ%s)' % (k, v[0], v[1], v[2]))

    print('\n' + '=' * 60)
    print('现在请在 SIREN 窗口拖动分屏线若干次。')
    input('拖完后按回车继续...')
    print('=' * 60)

    act_frames = snapshot(pg, '拖动期间')
    act = diff(act_frames)
    print('\n拖动期间变化的参数数:', len(act))
    for k, v in sorted(act.items(), key=lambda x: -abs(x[1][2]))[:30]:
        print('  %-16s %s → %s (Δ%s)%s' % (
            k, v[0], v[1], v[2], '  ← 基线也变' if k in base else '  ★新变化'))

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'base': base, 'action': act,
                   'base_n': len(base_frames), 'action_n': len(act_frames)},
                  f, ensure_ascii=False, indent=1)
    print('\n已写:', OUT)


if __name__ == '__main__':
    main()