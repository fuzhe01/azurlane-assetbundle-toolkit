"""按审核员要求补强：view.set 的判据必须读**渲染侧**，不能只读 HUD 自读。

## 审核员原话
```
⑦⑧合起来仍能被「只写状态、不碰渲染」的实现整体骗过
——这正是当前实现的实际形态
它们只校验了 HUD 自读，没有一条落在模型 scale/x/y 上
```

## 本轮补的判据（染渲侧）
```
① set({zoom:1.5}) 后 model.scale.x 必须变化（不是 HUD.zoom）
② set({offX:0.2}) 后 model.x 必须变化
③ set({offY:0.2}) 后 model.y 必须变化
④ 阴性：非法 patch 后 model.scale.x 不变
⑤ 还原后 model.scale.x 回到初值
```

## 页面内自检（用户建议的方案）
把全部断言写在页面 JS 里，一次求值跑完，把结果写进 DOM，外部只读一次。
这样避免反复连 CDP 造成的断连/超时。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 9940
MODEL = sys.argv[2] if len(sys.argv) > 2 else 'aerbien_3'

# ── 页面内自检脚本（一次求值跑完全部断言，结果写进 window.__SELFTEST）──
SELFTEST_JS = r"""
(function(){
  if(window.__SELFTEST) return JSON.stringify(window.__SELFTEST);
  var R = {pass:[], fail:[], info:{}};
  function ok(n, c, ev){ (c ? R.pass : R.fail).push({n:n, ev:String(ev==null?'':ev)}); }

  try{
    var s = window.__l2HudCollect();
    if(!s){ R.fail.push({n:'HUD 不可用', ev:''}); window.__SELFTEST=R; return JSON.stringify(R); }

    /* 🔴 2026-12-10：读 **apply 真正操作的 mdl**（__l2ApplyModel），
       不是 __l2ModelRef（那是 stage.children[0] 外层包装，scale 恒 1、x/y 恒 0） */
    var m = (window.__l2ApplyModel) || (window.__l2ModelRef ? window.__l2ModelRef() : null);
    if(!m){ R.fail.push({n:'模型不可用', ev:''}); window.__SELFTEST=R; return JSON.stringify(R); }

    R.info.skinKey = s.skinKey;
    R.info.hasView = !!(s.view && typeof s.view.set === 'function');

    // ── 渲染侧读法：pixi 容器 transform ──
    function snap(){
      return { sx: (m.scale && m.scale.x) || null,
               sy: (m.scale && m.scale.y) || null,
               x: m.x, y: m.y };
    }

    if(R.info.hasView){
      var v = s.view;
      var b0 = snap();
      R.info.before = b0;

      // ① zoom 必须改 model.scale.x
      var r1 = v.set({zoom: 1.5});
      var b1 = snap();
      R.info.afterZoom = b1;
      ok('① set({zoom:1.5}) 返回 true', r1 === true, r1);
      ok('② 渲染侧 model.scale.x **真的变了**',
         b1.sx !== null && b0.sx !== null && Math.abs(b1.sx - b0.sx) > 1e-6,
         b0.sx + ' → ' + b1.sx);

      // ② offX 必须改 model.x
      var r2 = v.set({zoom: 1, offX: 0.2});
      var b2 = snap();
      R.info.afterOffX = b2;
      ok('③ 渲染侧 model.x 真的变了（offX）',
         Math.abs(b2.x - b0.x) > 1e-6, b0.x + ' → ' + b2.x);

      // ③ offY 必须改 model.y
      var r3 = v.set({offX: 0, offY: 0.2});
      var b3 = snap();
      R.info.afterOffY = b3;
      ok('④ 渲染侧 model.y 真的变了（offY）',
         Math.abs(b3.y - b0.y) > 1e-6, b0.y + ' → ' + b3.y);

      // ⑤ 阴性：非法 patch 后渲染侧不变
      var bx = snap();
      var r4 = v.set({__bogus__: 9});
      var by = snap();
      ok('⑤ 阴性：非法 patch 返回 false', r4 === false, r4);
      ok('⑥ 阴性：非法 patch 后渲染侧不变',
         by.sx === bx.sx && by.x === bx.x && by.y === bx.y,
         'sx ' + bx.sx + '→' + by.sx + ' x ' + bx.x + '→' + by.x);

      // ⑥ 还原
      v.set({zoom: 1, offX: 0, offY: 0});
      var b9 = snap();
      ok('⑦ 还原后渲染侧接近初值',
         Math.abs(b9.sx - b0.sx) < 1e-6 && Math.abs(b9.x - b0.x) < 1e-6,
         'sx ' + b9.sx + ' vs ' + b0.sx);
    }

    // ── palette（等挂载 + 归因）──
    var p = s.palette;
    R.info.paletteNullish = !p;
    if(p){
      R.info.axes = p.axes; R.info.axisIdsN = (p.axisIds||[]).length;
      ok('⑧ palette axes === axisIds 长度', p.axes === (p.axisIds||[]).length,
         'axes=' + p.axes + ' ids=' + (p.axisIds||[]).length);
      ok('⑨ palette count === values 键数',
         p.count === Object.keys(p.values||{}).length,
         'count=' + p.count);
      ok('⑩ palette form=full', p.form === 'full', p.form);
    } else {
      // 归因：该模型有没有色轴参数
      var core = m.internalModel && m.internalModel.coreModel;
      var names = ['touch_drag11','touch_drag12','touch_drag13','touch_drag14'];
      var hit = 0;
      if(core && core.getParameterIndex){
        for(var i=0;i<names.length;i++) if(core.getParameterIndex(names[i])>=0) hit++;
      }
      R.info.axisParams = hit;
      R.info.mountedFor = window.__l2PaletteMountedFor || null;
      ok('⑪ palette null 归因：无色轴参数才允许 null', hit === 0,
         'axisParams=' + hit + ' mountedFor=' + R.info.mountedFor);
    }
  }catch(e){
    R.fail.push({n:'EXCEPTION', ev:String(e).slice(0,200)});
  }
  window.__SELFTEST = R;
  return JSON.stringify(R);
})()
"""


def find_page():
    for _ in range(20):
        try:
            with urllib.request.urlopen(
                    'http://127.0.0.1:%d/json/list' % PORT, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            for t in lst:
                if 'gallery_v2' in str(t.get('url', '')) and t.get('webSocketDebuggerUrl'):
                    return t
        except Exception:
            pass
        time.sleep(1)
    return None


t = find_page()
if not t:
    print('✗ 端口 %d 无 gallery target' % PORT)
    sys.exit(2)

ws = websocket.create_connection(t['webSocketDebuggerUrl'], timeout=60, max_size=None)
mid = [0]


def ev(expr):
    mid[0] += 1
    try:
        ws.settimeout(60)
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
        m = json.loads(ws.recv())
        r = m.get('result', {})
        if r.get('exceptionDetails'):
            return 'EVALERR ' + str(r['exceptionDetails'])[:200]
        return r.get('result', {}).get('value')
    except Exception as e:
        return 'CONNERR %s' % type(e).__name__


print('已连接端口 %d' % PORT)
print('就绪检查...')
for i in range(30):
    rs = ev('document.readyState')
    if rs == 'complete':
        break
    time.sleep(2)

cut = ev('(function(){var t=document.getElementById("mTabs");'
         'if(!t) return "no-mtabs";'
         'for(var i=0;i<t.children.length;i++){var c=t.children[i];'
         'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "ok"}}'
         'return "nf"})()')
print('切 tab:', cut)

print('等模型就绪...')
for i in range(30):
    time.sleep(2)
    if ev('(function(){try{return String(!!(window.__l2HudCollect&&window.__l2ModelRef&&window.__l2ModelRef()))}catch(e){return "E"}})()') == 'true':
        print('  就绪 @%ds' % ((i + 1) * 2))
        break
else:
    print('  超时')
    sys.exit(1)

# 等 palette 挂载（最多 15s）
print('等 palette 挂载...')
for i in range(15):
    mf = ev('String(window.__l2PaletteMountedFor||"")')
    if mf:
        print('  已挂载 @%ds mountedFor=%r' % (i + 1, mf))
        break
    time.sleep(1)

print()
print('=== 页面内自检（一次求值跑完全部断言）===')
raw = ev(SELFTEST_JS)
try:
    R = json.loads(raw) if isinstance(raw, str) and raw.startswith('{') else {}
except Exception:
    R = {}

if not R:
    print('自检失败:', raw)
    sys.exit(1)

print('  info:', json.dumps(R.get('info', {}), ensure_ascii=False))
print()
for it in (R.get('pass') or []):
    print('  ok   %-52s %s' % (it.get('n'), it.get('ev')))
for it in (R.get('fail') or []):
    print('  FAIL %-52s %s' % (it.get('n'), it.get('ev')))

np_ = len(R.get('pass') or [])
nf = len(R.get('fail') or [])
print()
print('=' * 72)
print('SUMMARY pass=%d fail=%d' % (np_, nf))
print('=' * 72)

try:
    ws.close()
except Exception:
    pass
sys.exit(0 if nf == 0 else 1)