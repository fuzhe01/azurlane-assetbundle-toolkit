#!/usr/bin/env python3
"""取值链静态核对（AGENTS §6.6）：确认状态触发面板 DOM 文本能还原产品的 triggerItems 组名。

背景：siren_hardlink_runtime_verify.py 靠按钮 .id 的文本推断动作组名。
lucide-vue-next 的 <Play> 图标会把 SVG 文本混进 textContent，若抽取方式不稳，
可能"读到的组名与产品实际播放的组不一致"却凑巧通过——本脚本把两条链并排打印：
  链 A：Vue 组件 setupState.triggerItems（产品喂给 StateTab 的真值）
  链 B：StateTab DOM 里每个 button.card .id 的文本（验证脚本读到的）
判据：两个列表做规范化后逐项相等；否则验证脚本的组名抽取必须修。

只读，不改页面状态；跑在 5199 dev server 上。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

BASE = 'http://127.0.0.1:5199/'
PREWARM = 'http://127.0.0.1:8777/gallery_v2/index.html'
SKIN = 'ougen_8'

CHAIN = r"""
(async function(){
  try{
    // A：找 App 组件 setupState（有 triggerItems / activeId）
    var all=document.querySelectorAll('*'), app=null, c, d;
    for(var i=0;i<all.length && !app;i++){
      c=all[i].__vueParentComponent; d=0;
      while(c && d<20){ var s=c.setupState||{};
        if(s.triggerItems!==undefined && s.activeId!==undefined){app=s;break;}
        c=c.parent; d++;
      }
    }
    if(!app) return JSON.stringify({err:'NO_APP'});
    var ti=app.triggerItems;
    if(ti&&ti.value) ti=ti.value;
    var truth=(ti||[]).map(function(x){return x&&x.id;}).filter(Boolean);
    // B：DOM 文本，模拟验证脚本的归一化
    var side=document.querySelector('aside.trigger-tabs');
    if(!side) return JSON.stringify({err:'NO_STATE_TAB', truth:truth});
    var toggle=side.querySelector(':scope > button.toggle');
    if(side.classList.contains('collapsed') && toggle) toggle.click();
    await new Promise(r=>setTimeout(r,350));
    var cards=[].slice.call(side.querySelectorAll('button.card'));
    var dom=cards.map(function(c){var e=c.querySelector('.id');
      return e?e.textContent.replace(/\s+/g,''):'';});
    return JSON.stringify({truth:truth, dom:dom, n_truth:truth.length, n_dom:dom.length});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

SELECT = r"""
(async function(skin){
  var side=document.querySelector('aside.side-tabs');
  if(!side) return 'NO_SIDE';
  var t=side.querySelector(':scope > button.toggle');
  if(side.classList.contains('collapsed') && t) t.click();
  await new Promise(r=>setTimeout(r,300));
  var inp=side.querySelector('input');
  var setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
  setter.call(inp,skin); inp.dispatchEvent(new Event('input',{bubbles:true}));
  await new Promise(r=>setTimeout(r,300));
  var hit=[].slice.call(side.querySelectorAll('button.card'))
    .find(function(b){return (b.title||'').indexOf(skin)>=0;});
  if(!hit) return 'CARD_NOT_FOUND';
  hit.click();
  return 'OK';
})(%s)
"""

def main():
    pg = cdp_helper.open_page(PREWARM, win=(1400, 900), tag='trigchk')
    try:
        pg.cmd('Page.enable')
        pg.cmd('Page.navigate', {'url': BASE})
        time.sleep(9)
        print('选皮肤:', pg.ev(SELECT % json.dumps(SKIN)))
        time.sleep(8)
        raw = pg.ev(CHAIN)
        data = json.loads(raw) if isinstance(raw, str) and raw.startswith('{') else {'err': raw}
        print('取值链:', json.dumps(data, ensure_ascii=False))
        # §6.6：判据必须真调用一次，读返回值——逐项比对两条链，并打印结论
        truth, dom = data.get('truth', []), data.get('dom', [])
        match = len(truth) > 0 and truth == dom
        print('判据: 产品 triggerItems %d 项 vs DOM %d 项 -> %s' % (
            len(truth), len(dom), '一致 PASS' if match else '不一致 FAIL'))
        sys.exit(0 if match else 1)
    finally:
        try:
            pg.close()
        except Exception:
            pass

if __name__ == '__main__':
    main()
