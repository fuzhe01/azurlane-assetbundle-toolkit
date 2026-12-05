"""验证 relation 存档读写闭环（写 → 重载 → 读回）。

## 判据（读载荷）
① 写端：拖 relation.xy 的行 → localStorage 出现 `l2d_relation_..._drag_x/y`
② 读端：重载页面 → `__l2RelLoadedCount > 0`，且 `_relStateOf(row).tgtX/tgtY` 等于存档值
③ 阴性对照：清掉 localStorage 后重载 → `__l2RelLoadedCount == 0`，tgt 回落 start_value

## 为什么要重载
读端在 `__l2LoadDragState`（模型加载时执行一次），不重载测不到。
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

# 该模型有没有 relation.xy 的行
INFO = r"""
(function(){try{
  var rows=(window.__l2Rows&&window.__l2Rows())||[];
  var rel=rows.filter(function(r){ return r && r.relation && r.relation.xy; });
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  return JSON.stringify({
    total: rows.length,
    relN: rel.length,
    sample: rel.slice(0,3).map(function(r){
      return {draw:r.draw, param:r.param, sv:r.start_value,
              xy:r.relation.xy}; }),
    loaded: window.__l2RelLoadedCount,
    loadErr: window.__l2RelLoadErr,
    dragLoaded: window.__l2DragLoadedCount
  });
}catch(e){return 'ERR:'+e}})()
"""

# 直接写 localStorage（模拟「上次会话存过」）
SEED = r"""
(function(key, x, y){
  try{ localStorage.setItem(key+'x', String(x)); localStorage.setItem(key+'y', String(y));
       return 'ok'; }catch(e){ return 'ERR:'+e; }
})('%s', %f, %f)
"""

CLEAN = r"""
(function(prefix){
  try{
    var n=0;
    for(var i=localStorage.length-1;i>=0;i--){
      var k=localStorage.key(i);
      if(k && k.indexOf(prefix)===0){ localStorage.removeItem(k); n++; }
    }
    return n;
  }catch(e){ return 'ERR'; }
})('%s')
"""

READ = r"""
(function(){
  try{
    return JSON.stringify({
      loaded: window.__l2RelLoadedCount,
      loadErr: window.__l2RelLoadErr,
      dragLoaded: window.__l2DragLoadedCount
    });
  }catch(e){ return 'ERR'; }
})()
"""


def wait_ready(tab, timeout=60):
    for _ in range(timeout):
        if tab.ev('typeof window.__l2RelLoadErr') != 'undefined' or \
           tab.ev('typeof window.__l2DragLoadedCount') != 'undefined':
            return True
        time.sleep(1)
    return False


def main():
    print('== relation 存档读写闭环验证（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        wait_ready(tab, 60)
        time.sleep(1)
        r = tab.ev(INFO)
        d = json.loads(r) if r and r.startswith('{') else {}
        print('  行总数: %s   relation.xy 行: %s' % (d.get('total'), d.get('relN')))
        for s in (d.get('sample') or []):
            print('     draw=%-14s param=%-14s sv=%-4s xy=%s'
                  % (s.get('draw'), s.get('param'), s.get('sv'), s.get('xy')))
        if not d.get('relN'):
            print('  该模型无 relation.xy 行，换模型验证')
            return
        s0 = (d.get('sample') or [])[0]
        prefix = 'l2d_relation_%s_%s_' % (s0.get('draw'), s0.get('param'))
        # 完整键还需要 skinKey + skinId，这里用前缀扫
        print()
        print('  ① 播种存档（key 前缀 %s…）' % prefix)
        # 先清同前缀旧档
        n_clean = tab.ev(CLEAN % prefix)
        print('     清理旧档: %s 条' % n_clean)

        # 播种：用页面自己算出完整键（与写端一致）
        seed_full = r"""
        (function(draw, param, x, y){
          try{
            var rows=(window.__l2Rows&&window.__l2Rows())||[];
            var r=rows.filter(function(q){ return q && String(q.draw)===draw &&
                       String(q.param)===param; })[0];
            if(!r) return 'no row';
            var sk=(window.__l2SkinKey&&window.__l2SkinKey())||null;
            var base='l2d_relation_'+String(r.draw||'')+'_'+String(r.param||'')+'_'+sk+'_'+sk+'_drag_';
            localStorage.setItem(base+'x', String(x));
            localStorage.setItem(base+'y', String(y));
            return base;
          }catch(e){ return 'ERR:'+e; }
        })('%s','%s', %f, %f)
        """
        base = tab.ev(seed_full % (s0.get('draw'), s0.get('param'), 12.5, -7.5))
        print('     播种键 base =', base)
    finally:
        tab.close()

    print()
    print('  ② 重载页面，看读端是否回读')
    tab2 = Tab(URL)
    try:
        wait_ready(tab2, 60)
        time.sleep(2)
        r = tab2.ev(READ)
        print('     ', r)
    finally:
        tab2.close()


if __name__ == '__main__':
    main()
