"""T17 取证：截图首页 + 列出「网格上方所有可见块」的几何与文本，定位「分段导航」。

只读，不改页面。用 CDP Page.captureScreenshot（不用 canvas.toDataURL，见项目教训）。
输出：
  ① 首页截图 .diag/t17_home.png（压缩后供查看）
  ② 候选块的 selector / 文本 / 矩形（top/height），按 top 排序
  ③ 特别标出高度 > 80px 的横向块（"一大段"的候选）
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
SHOT = os.path.join(ROOT, '.diag', 't17_home.png')

JS_SCAN = r"""(()=>{
  const out=[];
  const vw=innerWidth, vh=innerHeight;
  for(const el of document.body.querySelectorAll('*')){
    const r=el.getBoundingClientRect();
    if(r.width<40 || r.height<16) continue;
    if(r.top>vh*1.2) continue;                 // 只在首屏附近找
    const cs=getComputedStyle(el);
    if(cs.display==='none'||cs.visibility==='hidden'||+cs.opacity===0) continue;
    // 只收"横向条状"块：宽 >= 40% 视口，高 16..400
    if(r.width < vw*0.4) continue;
    if(r.height>400) continue;
    const txt=(el.textContent||'').replace(/\s+/g,' ').trim();
    out.push({
      tag:el.tagName.toLowerCase(),
      id:el.id||'',
      cls:(el.className&&typeof el.className==='string')?el.className.slice(0,60):'',
      top:Math.round(r.top), h:Math.round(r.height), w:Math.round(r.width),
      txt:txt.slice(0,120),
      nchild:el.children.length
    });
  }
  // 去重：同一 top+height 只留最具体（nchild 最小）的
  const seen=new Map();
  for(const x of out){
    const k=x.top+'|'+x.h+'|'+x.txt.slice(0,40);
    const p=seen.get(k);
    if(!p || x.nchild<p.nchild) seen.set(k,x);
  }
  const arr=[...seen.values()].sort((a,b)=>a.top-b.top);
  return JSON.stringify({vw,vh,n:arr.length,blocks:arr.slice(0,40)});
})()"""


def main():
    pg = cdp_helper.open_page(BASE + '/index.html', win=(1400, 1000), tag='t17')
    try:
        ok = False
        for _ in range(30):
            time.sleep(1.2)
            st = pg.ev("(typeof window.GALLERY!=='undefined' && typeof renderGrid==='function')?'ready':'no'")
            if st == 'ready':
                ok = True
                break
        print('页面就绪:', ok)
        if not ok:
            return 1
        time.sleep(2.0)

        raw = pg.ev(JS_SCAN)
        data = json.loads(raw)
        print('视口 %dx%d，候选横向块 %d 个' % (data['vw'], data['vh'], data['n']))
        print('-' * 100)
        print('%-6s %-6s %-6s %-12s %-22s %s' % ('top', 'h', 'w', 'id', 'class', 'text'))
        print('-' * 100)
        big = []
        for b in data['blocks']:
            mark = ' ★' if b['h'] >= 80 else ''
            print('%-6d %-6d %-6d %-12s %-22s %s%s'
                  % (b['top'], b['h'], b['w'], (b['id'] or '-')[:12],
                     (b['cls'] or '-')[:22], b['txt'][:52], mark))
            if b['h'] >= 80:
                big.append(b)
        print('-' * 100)
        print('高度 >=80px 的块 %d 个（"一大段"的候选）:' % len(big))
        for b in big:
            print('   %s#%s.%s  top=%d h=%d  txt=%s'
                  % (b['tag'], b['id'], (b['cls'] or '').split(' ')[0], b['top'], b['h'], b['txt'][:70]))

        # 截图：Page.shot() 内部就是 CDP Page.captureScreenshot（不用 canvas.toDataURL）
        try:
            pg.shot(SHOT)
            print('截图:', SHOT, os.path.getsize(SHOT), 'bytes')
        except Exception as e:
            print('截图失败:', e)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
