"""relation 存档闭环验证 v3：用页面自己的**写端**产生真实键，再验读端。

## v2 的问题
探针猜键格式得到 `l2d_relation_TouchDrag11__`（缺 skinKey/skinId），
读端按真实格式（`..._<skinKey>_<skinId>_drag_`）找不到 ⇒ relLoaded=0。

## v3 做法（不猜格式，闭环由页面完成）
① 页面内：找一行有 relation.xy 的行 → 调 `_relStateOf(row)` 设一个可识别值
   → 调 `window.__l2SaveDragTargets(row)`（写端自己会拼键）
② 扫 localStorage 拿到**真实键**
③ 清页面状态，重载
④ 读端应回读出该值
"""
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

SHIP = os.environ.get('SHIP', 'feiteliekaer_4')
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP

SEED = r"""
(function(px, py){
  try{
    var rows=(window.__l2Rows&&window.__l2Rows())||[];
    var r=rows.filter(function(q){ return q && q.relation && q.relation.xy; })[0];
    if(!r) return JSON.stringify({err:'no rel row'});
    if(typeof window.__l2ConsumeRelLoad!=='function')
      return JSON.stringify({err:'no consume exit'});
    /* 直接把待回读项塞进挂起表，再让消费函数落实 —— 这是读端同一段代码 */
    window.__l2PendingRelLoad=[{row:r, x:px, y:py}];
    var n=window.__l2ConsumeRelLoad();
    /* 用写端产生真实键（写端自己拼 skinKey/skinId） */
    var w='no save exit';
    try{ if(typeof window.__l2SaveDragTargets==='function'){
      w=String(window.__l2SaveDragTargets(r)); } }catch(e){ w='ERR:'+e; }
    /* 扫真实键 */
    var keys=[];
    for(var i=0;i<localStorage.length;i++){ var k=localStorage.key(i);
      if(k && k.indexOf('l2d_relation_')===0) keys.push(k); }
    return JSON.stringify({draw:r.draw, param:r.param, consumed:n, save:w,
      relKeys:keys, relKeysN:keys.length});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})(12.5, -7.5)
"""

READ = r"""
(function(){
  try{
    var keys=[];
    for(var i=0;i<localStorage.length;i++){ var k=localStorage.key(i);
      if(k && k.indexOf('l2d_relation_')===0) keys.push(k); }
    /* 读端实际落到的值 */
    var vals={};
    try{
      var rows=(window.__l2Rows&&window.__l2Rows())||[];
      var r=rows.filter(function(q){ return q && q.relation && q.relation.xy; })[0];
      if(r && typeof window.__l2RelStateProbe==='function'){
        var st=window.__l2RelStateProbe(r);
        if(st) vals={offX:st.offX, tgtX:st.tgtX, offY:st.offY, tgtY:st.tgtY};
      }
    }catch(e){}
    return JSON.stringify({
      relLoaded: window.__l2RelLoadedCount,
      relErr: window.__l2RelLoadErr,
      pendN: (window.__l2PendingRelLoad||[]).length,
      relKeysN: keys.length, relKeys: keys.slice(0,6), vals: vals
    });
  }catch(e){ return 'ERR:'+e; }
})()
"""


def ready(tab, n=60):
    for _ in range(n):
        if tab.ev('typeof window.__l2ConsumeRelLoad') == 'function':
            return True
        time.sleep(1)
    return False


def main():
    print('== relation 存档闭环验证 v3（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        if not ready(tab):
            print('  消费函数未就绪')
            return
        time.sleep(1)
        print('  ① 页面内播种（走写端产生真实键）:')
        print('    ', tab.ev(SEED))
    finally:
        tab.close()

    print()
    print('  ② 重载，验读端:')
    tab2 = Tab(URL)
    try:
        if not ready(tab2):
            print('  消费函数未就绪')
            return
        time.sleep(2.5)
        r = tab2.ev(READ)
        print('    ', r)
        try:
            d = json.loads(r)
        except Exception:
            d = {}
        print()
        print('  判定:')
        print('    __l2RelLoadedCount = %s' % d.get('relLoaded'))
        print('    __l2RelLoadErr     = %s' % d.get('relErr'))
        print('    挂起项数            = %s' % d.get('pendN'))
        print('    relation 存档键数   = %s' % d.get('relKeysN'))
        print('    键样例             = %s' % d.get('relKeys'))
        print('    读到的状态值        = %s' % d.get('vals'))
        print()
        if (d.get('relLoaded') or 0) > 0:
            print('  ✅ 读端回读生效（%d 项）' % d.get('relLoaded'))
        else:
            print('  ⚠️ 读端未回读到（键数 %s，挂起 %s）'
                  % (d.get('relKeysN'), d.get('pendN')))
    finally:
        tab2.close()


if __name__ == '__main__':
    main()
