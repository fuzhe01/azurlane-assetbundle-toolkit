"""验证 relation 存档跨重载保留 + 读端回读（同一 profile）。

## v3 失败原因
v3 用两个独立 Tab（两次 Tab() 调用），CDP 可能落到不同 profile / 清空 storage，
所以「重载后键消失」是**探针假阴性**，不是产品缺陷。

## 本版做法
用**同一个 Tab** 调 Page.navigate 重载，保证同一 profile / 同一 localStorage。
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
    window.__l2PendingRelLoad=[{row:r, x:px, y:py}];
    var n=window.__l2ConsumeRelLoad();
    var w=String(window.__l2SaveDragTargets(r));
    var keys=[];
    for(var i=0;i<localStorage.length;i++){ var k=localStorage.key(i);
      if(k.indexOf('l2d_relation_')===0) keys.push(k); }
    return JSON.stringify({draw:r.draw, consumed:n, save:w, keys:keys});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})(12.5, -7.5)
"""

READ = r"""
(function(){
  try{
    var keys=[];
    for(var i=0;i<localStorage.length;i++){ var k=localStorage.key(i);
      if(k.indexOf('l2d_relation_')===0) keys.push(k); }
    var vals={};
    try{
      var rows=(window.__l2Rows&&window.__l2Rows())||[];
      var r=rows.filter(function(q){ return q && q.relation && q.relation.xy; })[0];
      if(r && typeof window.__l2RelStateProbeRaw==='function'){
        vals=window.__l2RelStateProbeRaw(r)||{};
      }else if(r){
        /* 直接读挂起表 + 消费计数（不依赖新出口） */
        vals={pendN:(window.__l2PendingRelLoad||[]).length,
              loaded:window.__l2RelLoadedCount};
      }
    }catch(e){}
    return JSON.stringify({relLoaded:window.__l2RelLoadedCount,
      relErr:window.__l2RelLoadErr, relKeysN:keys.length,
      relKeys:keys.slice(0,4), vals:vals});
  }catch(e){ return 'ERR:'+e; }
})()
"""


def wait(tab, expr, n=60):
    for _ in range(n):
        if tab.ev('typeof %s' % expr) == 'function':
            return True
        time.sleep(1)
    return False


def main():
    print('== relation 存档跨重载闭环（同 Tab / %s）==' % SHIP)
    tab = Tab(URL)
    try:
        if not wait(tab, 'window.__l2ConsumeRelLoad'):
            print('  消费函数未就绪')
            return
        time.sleep(1.5)
        r = tab.ev(SEED)
        print('  ① 播种:', r)
        d = json.loads(r) if r and r.startswith('{') else {}
        if not d.get('keys'):
            print('  ❌ 写端没产生键，中止')
            return

        print()
        print('  ② 同 Tab 重载（Page.navigate）…')
        tab.cmd('Page.navigate', {'url': URL})
        time.sleep(3)

        if not wait(tab, 'window.__l2ConsumeRelLoad'):
            print('  重载后消费函数未就绪')
            return
        time.sleep(2)
        r2 = tab.ev(READ)
        print('  ③ 重载后:', r2)
        d2 = json.loads(r2) if r2 and r2.startswith('{') else {}
        print()
        print('  判定:')
        print('    键保留          = %s' % d2.get('relKeysN'))
        print('    __l2RelLoadedCount = %s' % d2.get('relLoaded'))
        print('    __l2RelLoadErr     = %s' % d2.get('relErr'))
        print()
        if (d2.get('relKeysN') or 0) > 0:
            print('  ✅ 存档跨重载保留（%d 个键）' % d2.get('relKeysN'))
            if (d2.get('relLoaded') or 0) > 0:
                print('  ✅ 读端回读生效（%d 项）' % d2.get('relLoaded'))
            else:
                print('  ⚠️ 键在但读端计数为 0 —— 查挂起表的构建条件')
        else:
            print('  ❌ 键未保留')
    finally:
        tab.close()


if __name__ == '__main__':
    main()
