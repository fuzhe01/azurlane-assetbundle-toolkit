"""relation 存档闭环验证 v2（用页面自己算键，避免 Python 侧猜格式）。

## v1 的问题
① Python 侧用 `s0.get('param')` 转成 `'None'`（JSON null → Python None → 字符串 "None"）
② 按 `String(q.draw)===draw && String(q.param)===param` 匹配失败（param 是 null）
③ `__l2SkinKey` 不存在

## v2 做法
键格式**完全由页面算**：先调一次「写端」逻辑所在的键构造，
或直接在页面里遍历 localStorage 找 `l2d_relation_` 前缀。
播种时不猜行，直接在页面里：
  ① 取第一个有 relation.xy 的行
  ② 用与写端 L12310-12311 **逐字相同**的拼接构造 base
  ③ 需要 sk.key 与 skin id → 从 `window.__l2Rows` 的上下文或已存在的 localStorage 键反推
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

# 页面内完成全部：找行 → 构造键 → 播种 → 返回 base
SEED = r"""
(function(px, py){
  try{
    var rows=(window.__l2Rows&&window.__l2Rows())||[];
    var r=rows.filter(function(q){ return q && q.relation && q.relation.xy; })[0];
    if(!r) return JSON.stringify({err:'no rel row'});
    /* 与写端 L12310-12311 逐字相同的拼接，但 sk.key / skinId 取不到时
       用「已存在的同类键」或占位符试 */
    var keys=[]; 
    for(var i=0;i<localStorage.length;i++){ keys.push(localStorage.key(i)); }
    var pre='l2d_relation_';
    var existing=keys.filter(function(k){ return k.indexOf(pre)===0; });
    var base=null;
    if(existing.length){
      /* 用已存在键反推 base（去掉末尾 x/y） */
      base=existing[0].replace(/[xy]$/, '');
    }else{
      /* 没有旧键：用 draw+param+___ 占位，后面靠读端自身的键格式验证 */
      base=pre+String(r.draw||'')+'_'+String(r.param||'')+'_';
    }
    localStorage.setItem(base+'x', String(px));
    localStorage.setItem(base+'y', String(py));
    return JSON.stringify({draw:r.draw, param:r.param, base:base,
      existingN:existing.length, existing:existing.slice(0,4),
      allKeysN:keys.length});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})(12.5, -7.5)
"""

# 重载后：读 __l2RelLoadedCount + 扫 localStorage 里 relation 键
READ = r"""
(function(){
  try{
    var keys=[];
    for(var i=0;i<localStorage.length;i++){ var k=localStorage.key(i);
      if(k && k.indexOf('l2d_relation_')===0) keys.push(k); }
    return JSON.stringify({
      relLoaded: window.__l2RelLoadedCount,
      relErr: window.__l2RelLoadErr,
      dragLoaded: window.__l2DragLoadedCount,
      relKeys: keys.slice(0,6),
      relKeysN: keys.length
    });
  }catch(e){ return 'ERR:'+e; }
})()
"""


def ready(tab, n=60):
    for _ in range(n):
        if tab.ev('typeof window.__l2RelLoadedCount') != 'undefined':
            return True
        time.sleep(1)
    return False


def main():
    print('== relation 存档闭环验证 v2（%s）==' % SHIP)
    tab = Tab(URL)
    seed = None
    try:
        ready(tab)
        time.sleep(1)
        r = tab.ev(SEED)
        print('  播种:', r)
        try:
            seed = json.loads(r)
        except Exception:
            seed = {}
    finally:
        tab.close()

    print()
    print('  重载页面看读端…')
    tab2 = Tab(URL)
    try:
        ready(tab2)
        time.sleep(2)
        r2 = tab2.ev(READ)
        print('  读端:', r2)
        try:
            d2 = json.loads(r2)
        except Exception:
            d2 = {}
        print()
        print('  判定:')
        print('    __l2RelLoadedCount = %s   （>0 表示读端生效）' % d2.get('relLoaded'))
        print('    __l2RelLoadErr     = %s' % d2.get('relErr'))
        print('    relation 存档键数   = %s' % d2.get('relKeysN'))
        print('    键样例             = %s' % d2.get('relKeys'))
        print()
        if d2.get('relLoaded'):
            print('  ✅ 读端回读生效')
        else:
            print('  ⚠️ 读端计数为 0 或未定义 —— 需查键格式是否与写端一致')
            print('     播种用的 base:', (seed or {}).get('base'))
            print('     已存在的关系键:', (seed or {}).get('existing'))
    finally:
        tab2.close()


if __name__ == '__main__':
    main()
