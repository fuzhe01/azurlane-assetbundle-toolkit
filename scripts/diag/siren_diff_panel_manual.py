#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SIREN「差分」面板采样器 —— 由操作者自己启动和控制。

## 用法
```
py -3 scripts/diag/siren_diff_panel_manual.py
```
流程：
  1. 脚本连上 SIREN、选 ougen_8、打开 HUD「差分」面板
  2. 打印「准备好了」并**等你按回车**（此时不要拖）
  3. 按回车后 → 立刻打印「★ 开始采样 20 秒 —— 现在拖分屏线」
  4. 20 秒后自动结束，写出参数变化报告

## 输出
  - 控制台：每 0.15 秒读一次面板文字，列出变化行
  - .diag/siren_diff_manual.json：完整采样
  - 重点：对比「按回车前最后一帧」与「采样期间」，找出拖动新增的参数

## 前提
  SIREN 在 5180、画廊静态页在 8777（cdp_helper 通过后者导航到前者）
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
OUT = os.path.join(ROOT, '.diag', 'siren_diff_manual.json')
DURATION = int(os.environ.get('DIFF_SEC', '20'))   # 采样时长，可用环境变量改


def connect():
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html',
                              win=(1400, 900), tag='diffmanual')
    pg.cmd('Page.enable')
    pg.cmd('Page.navigate', {'url': BASE})
    time.sleep(10)
    pg.ev(FIND_APP)
    pg.ev(SELECT % {'name': json.dumps('ougen_8')})
    time.sleep(6)
    pg.ev(FIND_CTX)
    # showDebug 是 Vue ref，必须点 Toolbar 的「调试信息」
    pg.ev("""(function(){
      var a=document.querySelectorAll('.hint-toggle');
      for(var i=0;i<a.length;i++){ if(a[i].textContent.indexOf('调试')>=0){
        if(!a[i].classList.contains('on')) a[i].click();
        return;
      }}
    })()""")
    time.sleep(2)
    return pg


POLL = r"""
(function(){
  try{
    var best=null,bs=-1;
    var els=document.querySelectorAll('div,span,section');
    for(var i=0;i<els.length;i++){
      var e=els[i], t=(e.textContent||'').trim();
      if(t.indexOf('差分')<0 || t.length>1500) continue;
      var score=(t.indexOf('Param')>=0||t.indexOf('→')>=0?100:0)-t.length/10;
      if(score>bs){bs=score;best=e;}
    }
    return best?(best.textContent||'').trim():'NO_PANEL';
  }catch(e){return 'ERR '+e;}
})()
"""


def param_ids(text):
    import re
    return set(re.findall(r'Param\w+', text or ''))


def main():
    print('连接 SIREN 并准备「差分」面板...')
    pg = connect()
    initial = pg.ev(POLL) or ''
    print('面板初始文本:', initial[:180].replace('\n', ' | '))
    if 'NO_PANEL' in initial or 'ERR' in initial:
        print('❌ 面板没找到。请在 SIREN 里手动打开 HUD「调试信息」，然后重跑本脚本。')
        return

    print('\n' + '=' * 64)
    print('✅ 准备好了。现在**先不要拖**。')
    input('准备好后按回车 —— 回车后立即开始采样 >>> ')
    print('=' * 64)

    t0 = time.time()
    print('★ 开始采样 %d 秒 —— 现在拖分屏线！' % DURATION)
    frames = []
    while time.time() - t0 < DURATION:
        txt = pg.ev(POLL) or ''
        ts = round(time.time() - t0, 2)
        if not frames or txt != frames[-1][1]:
            frames.append([ts, txt])
        time.sleep(0.15)
    print('★ 采样结束，共 %d 次面板文本变化' % len(frames))

    # 分析：采样中出现的参数 vs 初始
    p0 = param_ids(initial)
    p1 = set()
    for _, t in frames:
        p1 |= param_ids(t)
    new = p1 - p0
    print('\n初始参数:', sorted(p0))
    print('采样参数:', sorted(p1))
    print('★ 采样中新增:', sorted(new) if new else '（无）')

    print('\n=== 采样期间面板变化（前 15 条）===')
    for ts, txt in frames[:15]:
        print('[%.2fs] %s' % (ts, txt[:180].replace('\n', ' | ')))

    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'initial': initial, 'frames': frames,
                   'params_initial': sorted(p0), 'params_during': sorted(p1),
                   'params_new': sorted(new)}, f, ensure_ascii=False, indent=1)
    print('\n已写:', OUT)


if __name__ == '__main__':
    main()