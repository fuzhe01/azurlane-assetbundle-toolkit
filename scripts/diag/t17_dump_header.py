"""T17 第二步：把 header 的完整 DOM 结构与文本打出来，确认「一大段」具体是什么。

只读。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')

JS = r"""(()=>{
  const h=document.querySelector('header');
  if(!h) return JSON.stringify({err:'no header'});
  const hr=h.getBoundingClientRect();
  const kids=[];
  for(const el of h.children){
    const r=el.getBoundingClientRect();
    kids.push({
      tag:el.tagName.toLowerCase(), id:el.id||'',
      cls:(typeof el.className==='string')?el.className:'',
      top:Math.round(r.top-hr.top), h:Math.round(r.height), w:Math.round(r.width),
      txt:(el.textContent||'').replace(/\s+/g,' ').trim().slice(0,220),
      nbtn:el.querySelectorAll('button').length
    });
  }
  // 阵营那排按钮的完整清单
  const fac=[...document.querySelectorAll('#fFaction option')].map(o=>o.textContent.trim());
  // header 里所有 button
  const btns=[...h.querySelectorAll('button')].map(b=>({
    t:(b.textContent||'').trim().slice(0,30),
    c:b.dataset.c||b.dataset.k||'',
    on:b.classList.contains('on')
  }));
  return JSON.stringify({
    header:{h:Math.round(hr.height), w:Math.round(hr.width), scrollH:h.scrollHeight},
    kids, nButtons:h.querySelectorAll('button').length,
    factionOptions:fac, buttons:btns.slice(0,60)
  });
})()"""

JS_TITLES = r"""(()=>{
  // header 里每个"标签 + 控件"的小分组（.ctl 等）
  const out=[];
  for(const el of document.querySelectorAll('header .ctl, header .seg, header .opt, header h1, header .logo')){
    const r=el.getBoundingClientRect();
    out.push({cls:(typeof el.className==='string')?el.className:'', id:el.id||'',
      h:Math.round(r.height), w:Math.round(r.width),
      txt:(el.textContent||'').replace(/\s+/g,' ').trim().slice(0,100)});
  }
  return JSON.stringify(out);
})()"""


def main():
    pg = cdp_helper.open_page(BASE + '/index.html', win=(1400, 1000), tag='t17b')
    try:
        for _ in range(30):
            time.sleep(1.2)
            if pg.ev("(typeof renderGrid==='function')?'y':'n'") == 'y':
                break
        time.sleep(1.5)

        d = json.loads(pg.ev(JS))
        print('=== header 尺寸 ===')
        print('  height=%d width=%d scrollHeight=%d' % (d['header']['h'], d['header']['w'], d['header']['scrollH']))
        print('  内部 button 数 = %d' % d['nButtons'])
        print()
        print('=== header 直接子块 ===')
        for k in d['kids']:
            print('  %-8s #%-10s .%-20s top=%-4d h=%-4d w=%-5d btn=%-3d %s'
                  % (k['tag'], k['id'] or '-', (k['cls'] or '-')[:20], k['top'], k['h'], k['w'], k['nbtn'], k['txt'][:70]))
        print()
        print('=== 阵营下拉的选项（%d 个）===' % len(d['factionOptions']))
        print('  ' + ' | '.join(d['factionOptions']))
        print()
        print('=== header 内所有 button（%d 个，显示前 40）===' % len(d['buttons']))
        for i, b in enumerate(d['buttons'][:40]):
            print('  %2d  on=%-5s %-10s %s' % (i, b['on'], b['c'] or '-', b['t']))

        print()
        print('=== .ctl / .seg / .opt 分组 ===')
        t = json.loads(pg.ev(JS_TITLES))
        for x in t:
            print('  .%-22s #%-10s h=%-3d w=%-5d %s' % ((x['cls'] or '-')[:22], x['id'] or '-', x['h'], x['w'], x['txt'][:80]))
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
