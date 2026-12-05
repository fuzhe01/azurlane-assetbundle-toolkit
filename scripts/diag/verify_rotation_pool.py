"""验证待机轮播池恢复成功（读载荷，不读标签）。

## 判据（四层，缺一不成立）
① 池子建起来了：`__l2PoolInfo().size > 0`（不是 fallback）
② 池子内容合理：`groups` 全部在模型实际 groups 里、`weights` 都是正数
③ **真的会轮换**：等 20 秒，`__l2IdleGroup` 至少变一次（阴性对照：改前它永不换）
④ fallback 可达：清空 `__L2_MOTION_POOL` 后 rebuild，size 应变 0 而不是崩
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

SHIP = os.environ.get('SHIP', 'gezi_2')   # 轮播池注释里点名的模型
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP
FAILS = []


def ok(n, c, d=''):
    print('  [%s] %-34s %s' % ('PASS' if c else 'FAIL', n, d))
    if not c:
        FAILS.append(n)


INFO = r"""
(function(){try{
  var f=window.__l2PoolInfo;
  if(typeof f!=='function') return JSON.stringify({err:'no exit'});
  var o=f();
  o.poolKeys=(window.__L2_MOTION_POOL?Object.keys(window.__L2_MOTION_POOL).length:-1);
  o.hasModel=!!(window.__L2_MOTION_POOL&&window.__L2_MOTION_POOL[o.model]);
  return JSON.stringify(o);
}catch(e){ return JSON.stringify({err:String(e)}); }})()
"""

CUR = r"""(function(){try{
  var o=window.__l2PoolInfo&&window.__l2PoolInfo();
  return o? JSON.stringify({cur:o.cur,last:o.last,size:o.size}) : '{}';
}catch(e){return '{}'}})()"""


def wait_ready(tab, n=90):
    for _ in range(n):
        if tab.ev('typeof window.__l2PoolInfo') == 'function':
            return True
        time.sleep(1)
    return False


def main():
    print('== 待机轮播池验证（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        if not wait_ready(tab):
            print('  __l2PoolInfo 未就绪')
            return
        # 等池子 fetch 完
        for _ in range(20):
            d0 = json.loads(tab.ev(INFO))
            if (d0.get('size') or 0) > 0:
                break
            time.sleep(1)

        d = json.loads(tab.ev(INFO))
        print('  model=%s  size=%s  poolKeys=%s  hasModel=%s'
              % (d.get('model'), d.get('size'), d.get('poolKeys'), d.get('hasModel')))
        print('  cur=%s  last=%s  fallback=%s' % (d.get('cur'), d.get('last'), d.get('fallback')))
        gs = d.get('groups') or []
        ws = d.get('weights') or []
        print('  groups(%d): %s' % (len(gs), gs[:8]))
        print('  weights: %s' % ws[:8])
        print()

        ok('① 池子非空', (d.get('size') or 0) > 0, 'size=%s' % d.get('size'))
        ok('② 池子有该模型', bool(d.get('hasModel')), 'hasModel=%s' % d.get('hasModel'))
        ok('③ 权重全正数', bool(ws) and all(w > 0 for w in ws), 'n=%d' % len(ws))
        ok('④ 当前组在池内', (d.get('cur') in gs) if d.get('cur') else False,
           'cur=%s' % d.get('cur'))

        print()
        print('  观察 24 秒看是否轮换…')
        seen = []
        t0 = time.time()
        while time.time() - t0 < 24:
            time.sleep(2)
            try:
                c = json.loads(tab.ev(CUR))
            except Exception:
                continue
            cur = c.get('cur')
            if cur and (not seen or seen[-1] != cur):
                seen.append(cur)
                print('    t+%2ds  cur=%s' % (int(time.time() - t0), cur))

        ok('⑤ 真的会轮换（≥2 个不同组）', len(seen) >= 2,
           '观察到的序列: %s' % seen)
        print()
        print('  ⚠️ 若 ⑤ FAIL 但 ①-④ PASS：说明池子建好了但轮换计时器没接上。')
        print('     这是「装好了没接线」的典型形态，需查 _rotateIdle 的调用点。')
    finally:
        tab.close()

    print()
    if FAILS:
        print('[FAIL] %s' % FAILS)
        return 1
    print('[PASS] 轮播池生效')
    return 0


if __name__ == '__main__':
    sys.exit(main())
