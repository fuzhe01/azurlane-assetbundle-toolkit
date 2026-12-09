"""验证切换到 l2d_behavior 后 STATE_TOGGLES 建表是否正确。

## 对比
- 默认（旧链 map）：STOGS 应等于 map 的 circle 集
- `?beh=1`（新链 behavior）：STOGS 应等于 behavior 的 state_toggle 集

## 关键验证模型（compare_chains 报的 5 个差异）
```
ankeleiqi_3   真源 0 / map 5（污染）  / behavior 0
qiershazhi_2  真源 6 / map 2（漏）    / behavior 6
bisimai_4     真源 8 / map 9（多1）   / behavior 8
yingxianzuo_3 真源 3 / map 4（多1）   / behavior 3
buleisite_2   真源 3 / map 0（全漏）  / behavior 3
```
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'for(var i=0;i<tl.children.length;i++){var c=tl.children[i];'
       'if(c.dataset&&c.dataset.k==="live2d"){'
       'if(!c.classList.contains("on"))c.click();return "OK";}}return "NO";})()')

STOGS = r"""(function(){
  var info=window.__stateTogglesInfo?window.__stateTogglesInfo():null;
  if(!info) return JSON.stringify({err:'NO_EXPORT'});
  return JSON.stringify({
    ids: info.map(function(t){return t.id;}),
    buildSize: window.__l2BehBuildSize,
    buildErr: window.__l2BehBuildErr||null,
    useBeh: window.__l2UseBehavior===1
  });
})()"""

# expect = 真源**唯一 param** 数（同 param 多 draw 只算 1）
CASES = [
    ('ankeleiqi_3', 0),
    ('qiershazhi_2', 6),
    ('bisimai_4', 8),
    ('yingxianzuo_3', 3),
    ('buleisite_2', 3),
]


def run(model, beh=False):
    url = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % model
    if beh:
        url += '&beh=1'
    pg = cdp_helper.open_page(url, win=(1400, 900), tag=('beh_' if beh else 'old_') + model[:12])
    try:
        time.sleep(22)
        pg.ev(CUT)
        time.sleep(16)
        r = pg.ev(STOGS)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        return r
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass
        time.sleep(2.5)   # 避免连续开页面时资源竞争（实测 bisimai_4 单测对、批量错）


print('%-16s %-6s %-6s %-10s %s' % ('model', '真源', '旧链', '新链', '判定'))
print('-' * 70)
for m, expect in CASES:
    old = run(m, beh=False)
    new = run(m, beh=True)
    # 判据：比较**唯一 param**（同 param 可被多个 draw 控制，是真源合法形态）
    o_set = set(old.get('ids') or [])
    n_set = set(new.get('ids') or [])
    o = len(o_set)
    n = len(n_set)
    tgt = expect if expect > 0 else 0
    verdict = []
    if o == tgt:
        verdict.append('旧链✅')
    else:
        verdict.append('旧链❌(%d)' % o)
    if n == tgt:
        verdict.append('新链✅')
    else:
        verdict.append('新链❌(%d)' % n)
    print('%-16s %-6d %-6d %-10d %s'
          % (m, expect, o, n, ' '.join(verdict)))
    if new.get('ids'):
        print('    新链 params: %s' % sorted(n_set)[:8])
    if old.get('buildErr') or new.get('buildErr'):
        print('    buildErr old=%s new=%s' % (old.get('buildErr'), new.get('buildErr')))
    print('    buildSize old=%s new=%s' % (old.get('buildSize'), new.get('buildSize')))