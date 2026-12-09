"""查 ankele iqi_3 的 TouchDrag20 在哪个待机组下可点。

## 背景
`STOGS` 已确认含 `touch_drag20`（数据修复生效），但 `idle1` 下 `SCREENOF` 返回 null。
这与 `feiteliekaer_4` 的 TouchDrag6/7/8 同类：drawable 在某些组下被 moc3 挪到画布外。

## 手段
遍历模型的待机组，每组播完读 drawable 的 vis + bbox + SCREENOF。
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
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

READY = ('(function(){return typeof window.__l2play==="function" '
         '&& !!(window.__l2ModelRef&&window.__l2ModelRef())})()')
GROUP = ('(function(){try{var m=window.__l2ModelRef();'
         'return m?String(m.internalModel.motionManager.state.currentGroup||""):""}'
         'catch(e){return ""}})()')

# 一次调用：读 drawable 的 vis + bbox + SCREENOF
PROBE = r"""(function(n){
  var o={name:n};
  try{
    var m=window.__l2ModelRef(), cm=m.internalModel.coreModel;
    var di=cm.getDrawableIndex(n);
    if(di<0){ o.err='NO_DRAWABLE'; return JSON.stringify(o); }
    o.vis=!!cm.getDrawableDynamicFlagIsVisible(di);
    o.op=+cm.getDrawableOpacity(di).toFixed(2);
    var vs=cm.getDrawableVertexPositions(di);
    if(vs && vs.length>=8){
      var xs=[],ys=[];
      for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
      o.bbox=[+Math.min.apply(null,xs).toFixed(0),+Math.min.apply(null,ys).toFixed(0),
              +Math.max.apply(null,xs).toFixed(0),+Math.max.apply(null,ys).toFixed(0)];
    }
  }catch(e){ o.err=String(e).slice(0,50); }
  try{
    var s=window.__L2_SCREENOF?window.__L2_SCREENOF(n):null;
    o.sof=(s&&s.cx!==undefined)?[s.cx,s.cy,s.n]:null;
  }catch(e){}
  return JSON.stringify(o);
})"""

GROUPS_JS = ('(function(){try{var m=window.__l2ModelRef();'
             'var d=m.internalModel.motionManager.definitions||{};'
             'return JSON.stringify(Object.keys(d));}catch(e){return "[]"}})()')

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ankeleiqi_3',
                          win=(1400, 900), tag='v20find')
try:
    time.sleep(22)
    pg.ev(CUT)

    ok = False
    for _ in range(40):
        try:
            if pg.ev(READY) is True:
                ok = True
                break
        except Exception:
            pass
        time.sleep(0.75)
    if not ok:
        print('未就绪')
        raise SystemExit(1)

    # 等 login 结束
    for _ in range(30):
        time.sleep(1.0)
        if pg.ev(GROUP) not in ('login', ''):
            break

    groups = json.loads(pg.ev(GROUPS_JS) or '[]')
    print('组数:', len(groups))
    # 只试前 14 个组（idle 系列优先）
    order = ([g for g in groups if g.startswith('idle')][:14]
             + [g for g in groups if not g.startswith('idle')][:6])
    print('将要试:', order)

    print('\n组名             TouchDrag20 状态')
    print('-' * 62)
    hits = []
    for g in order:
        r = pg.ev('(function(){try{return String(window.__l2play(%s))}catch(e){return "ERR"}})()'
                  % json.dumps(g))
        time.sleep(1.6)
        cur = pg.ev(GROUP)
        p = json.loads(pg.ev(PROBE + '(' + json.dumps('TouchDrag20') + ')') or '{}')
        mark = ''
        if p.get('sof'):
            mark = '  ← ✅ 可点'
            hits.append((g, p))
        print('%-16s vis=%-5s bbox=%-24s sof=%-14s%s'
              % (g, p.get('vis'), str(p.get('bbox')), str(p.get('sof')), mark))

    print()
    if hits:
        print('可点的组:', [h[0] for h in hits])
        for g, p in hits[:3]:
            print('  %s -> %s' % (g, p))
    else:
        print('❌ 所有试过的组下 TouchDrag20 都不可点')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass