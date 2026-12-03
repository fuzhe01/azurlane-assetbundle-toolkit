#!/usr/bin/env python3
"""连 SIREN，打开 HUD「差分」面板，并在用户拖动分屏线期间记录它的文字。

关键点：
- 差分面板 = PlaybackGroup.vue GroupSection(title="差分", group-key="diff")
  显示条件是 hud.motionDiff 非空 + showDebug + HUD 展开
- GroupSection 折叠态存 localStorage 'l2d-hud-groups'
- 用户截图里面板是开着的 ⇒ 需要复现同样的 HUD 状态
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
OUT = os.path.join(ROOT, '.diag', 'siren_diff_panel_trace.json')

# 打开 HUD 调试 + 展开 diff 分组（在页面加载前写 localStorage，然后 reload）
PREP = r"""
(function(){
  try{
    var g=JSON.parse(localStorage.getItem('l2d-hud-groups')||'{}');
    g['diff']=true; g['playback']=true; g['debug']=true;
    localStorage.setItem('l2d-hud-groups', JSON.stringify(g));
    localStorage.setItem('l2d-show-debug','1');
    return JSON.stringify({groups:g});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

FIND_PANEL = r"""
(function(){
  try{
    var els=document.querySelectorAll('*');
    var out=[];
    for(var i=0;i<els.length;i++){
      var e=els[i], t=(e.textContent||'').trim();
      if(t.indexOf('差分')>=0 && t.length<1200){
        out.push({tag:e.tagName, cls:String(e.className||'').slice(0,80),
          len:t.length, text:t.slice(0,500)});
      }
    }
    return JSON.stringify(out.slice(0,6));
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

POLL = r"""
(function(){
  try{
    var best=null,bs=-1;
    var els=document.querySelectorAll('div,span,section');
    for(var i=0;i<els.length;i++){
      var e=els[i], t=(e.textContent||'').trim();
      if(t.indexOf('差分')<0) continue;
      var score=(t.indexOf('Param')>=0||t.indexOf('→')>=0?100:0)-t.length/10;
      if(score>bs){bs=score;best=e;}
    }
    return best?(best.textContent||'').trim():'NO_PANEL';
  }catch(e){return 'ERR '+e;}
})()
"""


def sample(pg, seconds, interval, label):
    out = []
    t0 = time.time()
    while time.time() - t0 < seconds:
        txt = pg.ev(POLL) or ''
        if not out or txt != out[-1][1]:
            out.append([round(time.time() - t0, 2), txt])
        time.sleep(interval)
    print('%s: %d 次文本变化' % (label, len(out)))
    return out


def main():
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',
                              win=(1400, 900), tag='diffpanel')
    pg.cmd('Page.enable')
    pg.cmd('Page.navigate', {'url': BASE})
    time.sleep(8)
    print('准备 HUD:', pg.ev(PREP))
    pg.cmd('Page.navigate', {'url': BASE})   # reload 让 localStorage 生效
    time.sleep(10)
    print('页面:', pg.ev('document.title'))
    pg.ev(FIND_APP)
    print('选模型:', pg.ev(SELECT % {'name': json.dumps('ougen_8')}))
    time.sleep(6)
    pg.ev(FIND_CTX)

    # showDebug 是 L2dStage.vue 的 ref(false)，不在 localStorage ⇒ 必须点工具按钮
    # （Toolbar.vue:17 .hint-toggle「调试信息」）
    print('点调试信息:', pg.ev("""(function(){
      var a=document.querySelectorAll('.hint-toggle');
      for(var i=0;i<a.length;i++){ if(a[i].textContent.indexOf('调试')>=0){
        if(a[i].classList.contains('on')) return 'already on';
        a[i].click(); return 'clicked';
      }}
      return 'not found';
    })()"""))
    time.sleep(2)

    print('\n=== 找面板 ===')
    panels = pg.ev(FIND_PANEL)
    print(str(panels)[:900])

    print('\n>>> 基线 3 秒（不操作）...')
    base = sample(pg, 3, 0.3, '基线')
    for t, txt in base[:3]:
        print('  [%.2fs] %s' % (t, txt[:160].replace('\n', ' | ')))

    wait_s = int(os.environ.get('DIFF_WAIT_SEC', '40'))
    print('\n' + '=' * 60)
    print('现在请在 SIREN 窗口拖动分屏线（接下来 %d 秒都在记录）...' % wait_s)
    print('=' * 60)

    print('\n>>> 拖动期间 %d 秒（高频记录）...' % wait_s)
    act = sample(pg, wait_s, 0.15, '拖动期间')
    print('\n=== 面板文本变化序列 ===')
    for t, txt in act[:20]:
        print('  [%.2fs] %s' % (t, txt[:200].replace('\n', ' | ')))

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'panels': panels, 'base': base, 'action': act},
                  f, ensure_ascii=False, indent=1)
    print('\n已写:', OUT)


if __name__ == '__main__':
    main()