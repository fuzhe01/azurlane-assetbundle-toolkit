"""用已存在的 CDP 端口验证（不负责启动浏览器）。

## 为什么单独拆出来
```
实测：Edge 的启动器进程会立刻退出（proc.HasExited=True），
      但真正的浏览器进程仍在跑、CDP 端口是通的。
⇒ chrome_tree.launch 的返回值不可用于判活；
  启动与验证必须解耦：外部起浏览器，本脚本只管连和验。
```

## 用法
```
py -3 scripts/diag/verify_hud_group3_attach.py --port 9870 --model aerbien_3
```
"""
import argparse
import json
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402

pass_ = 0
fail = 0


def chk(n, cond, ev_=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-52s %s' % (n, ev_))
    else:
        fail += 1
        print('  FAIL %-52s %s' % (n, ev_))


ap = argparse.ArgumentParser()
ap.add_argument('--port', type=int, required=True)
ap.add_argument('--model', default='aerbien_3')
a = ap.parse_args()

ws = [None]
mid = [0]


def connect():
    for _ in range(30):
        try:
            tabs = json.load(urllib.request.urlopen(
                'http://127.0.0.1:%d/json' % a.port, timeout=3))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                if ws[0]:
                    try:
                        ws[0].close()
                    except Exception:
                        pass
                ws[0] = websocket.create_connection(tt[0], timeout=30, max_size=None)
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


def ev(expr):
    mid[0] += 1
    try:
        ws[0].settimeout(30)
        ws[0].send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                               'params': {'expression': expr, 'returnByValue': True,
                                          'awaitPromise': True}}))
        m = json.loads(ws[0].recv())
        r = m.get('result', {})
        if r.get('exceptionDetails'):
            return 'EVALERR ' + str(r['exceptionDetails'])[:120]
        return r.get('result', {}).get('value')
    except Exception as e:
        return 'CONNERR %s' % type(e).__name__


if not connect():
    print('✗ 连不上端口 %d' % a.port)
    sys.exit(2)
print('已连接端口 %d' % a.port)

# ① readyState
rs_ok = False
for i in range(30):
    if ev('document.readyState') == 'complete':
        rs_ok = True
        break
    time.sleep(2)
chk('前置①：readyState=complete', rs_ok)

# ② 切 live2d tab（必须先切）
cut = ev('(function(){var t=document.getElementById("mTabs");'
         'if(!t) return "no-mtabs";'
         'for(var i=0;i<t.children.length;i++){var c=t.children[i];'
         'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "ok"}}'
         'return "nf"})()')
print('切 tab:', cut)
chk('前置②：live2d tab 切换', cut == 'ok', str(cut))

# ③ 等模型
st = False
for i in range(24):
    time.sleep(3)
    f = ev('(function(){try{return String(!!(window.__l2HudCollect&&window.__l2ModelRef&&window.__l2ModelRef()))}catch(e){return "E"}})()')
    if f == 'true':
        st = True
        print('  模型就绪 @%ds' % ((i + 1) * 3))
        break
chk('前置③：模型就绪', st)

if not st:
    print()
    print('=' * 70)
    print('SUMMARY pass=%d fail=%d' % (pass_, fail))
    sys.exit(1)

# 等 behavior
for _ in range(20):
    time.sleep(1)
    if ev('(function(){try{var s=window.__l2HudCollect();'
          'return String(!!(s&&window.__l2Behavior&&window.__l2Behavior(s.skinKey)))}'
          'catch(e){return "false"}})()') == 'true':
        break

# ═══ 取景 ═══
print()
print('=== 取景（view）===')
vw = ev('(function(){try{'
        'var s=window.__l2HudCollect();var v=s.view;'
        'if(!v) return JSON.stringify({err:"null"});'
        'return JSON.stringify({zoom:v.zoom,offX:v.offX,offY:v.offY,'
        'dragScale:v.dragScale,scale:v.scale,'
        'zoomIsNum:(typeof v.zoom==="number"),'
        'offXIsNum:(typeof v.offX==="number"),'
        'offYIsNum:(typeof v.offY==="number"),'
        'hasSet:(typeof v.set==="function")});'
        '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
print(' ', vw)
try:
    vj = json.loads(vw) if isinstance(vw, str) and vw.startswith('{') else {}
except Exception:
    vj = {}
chk('view① 可读', 'err' not in vj, str(vj.get('err', '')))
if 'err' not in vj:
    chk('view② zoom/offX/offY 都是数字',
        vj.get('zoomIsNum') and vj.get('offXIsNum') and vj.get('offYIsNum'))
    chk('view③ 默认 zoom===1', vj.get('zoom') == 1)
    chk('view④ 默认 offX/offY===0', vj.get('offX') == 0 and vj.get('offY') == 0)
    chk('view⑤ 有 set(patch)（对齐 SIREN:210）', vj.get('hasSet') is True,
        'hasSet=%r' % vj.get('hasSet'))

    # 成对：set 真改
    print()
    print('=== view.set 成对验证（真改 vs 非法 patch）===')
    st2 = ev('(function(){try{'
             'var s=window.__l2HudCollect();var v=s.view;'
             'var before=v.zoom;'
             'var r1=v.set({zoom:1.5});'
             'var s2=window.__l2HudCollect();'
             'var after=s2.view.zoom;'
             'var r2=s2.view.set({__bogus__: 9});'
             'var s3=window.__l2HudCollect();'
             'var after2=s3.view.zoom;'
             'try{ s3.view.set({zoom:before}); }catch(e){}'
             'return JSON.stringify({before:before,r1:r1,after:after,'
             'r2:r2,after2:after2});'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,70)})}})()')
    print(' ', st2)
    try:
        sj = json.loads(st2) if isinstance(st2, str) and st2.startswith('{') else {}
    except Exception:
        sj = {}
    if 'err' not in sj:
        chk('view⑥ set({zoom:1.5}) 返回 true', sj.get('r1') is True, 'r1=%r' % sj.get('r1'))
        chk('view⑦ set 后 zoom 真的变成 1.5', sj.get('after') == 1.5,
            'before=%r after=%r' % (sj.get('before'), sj.get('after')))
        chk('view⑧ 阴性：非法 patch 返回 false 且不改变 zoom',
            sj.get('r2') is False and sj.get('after2') == sj.get('after'),
            'r2=%r after2=%r' % (sj.get('r2'), sj.get('after2')))

# ═══ 调色板 ═══
print()
print('=== 调色板 ===')

# 🔴 2026-12-10 自查修正：palette 挂载是**异步**的
# ```
# index.html:15195-15208 的 setInterval(1000ms) 看门狗：
#   want = window.__l2PaletteWant   ← renderLive2D 里赋值（L3901）
#   if (__l2ModelRef() 就绪) l2PaletteMount(core, want)  ← 这里才填 L2PALETTE.axes
# ⇒ 模型就绪后最多再等 1s 才挂载
# ⇒ 原来立刻读 ⇒ axes=null ⇒ 我把它当"诚实值" ⇒ **假绿**
# ```
print('等 palette 挂载（看门狗 1s 一次，最多 12s）...')
mounted = False
for i in range(12):
    mv = ev('(function(){try{'
            'var s=window.__l2HudCollect();var sk=s?s.skinKey:"";'
            'return JSON.stringify({mountedFor:window.__l2PaletteMountedFor||null,'
            'want:window.__l2PaletteWant||null,skin:sk});'
            '}catch(e){return "{}"}})()')
    try:
        import json as _j
        mj = _j.loads(mv) if isinstance(mv, str) else {}
    except Exception:
        mj = {}
    if mj.get('mountedFor') and mj.get('mountedFor') == mj.get('want'):
        mounted = True
        print('  已挂载 @%ds (mountedFor=%r)' % (i + 1, mj.get('mountedFor')))
        break
    import time as _t
    _t.sleep(1)

if not mounted:
    print('  12s 内未挂载（mountedFor 仍为 %r）' % (mj.get('mountedFor') if 'mj' in dir() else None))

pal = ev('(function(){try{'
         'var s=window.__l2HudCollect();var p=s.palette;'
         'if(!p) return JSON.stringify({nullish:true});'
         'var vk=p.values?Object.keys(p.values):[];'
         'return JSON.stringify({axes:p.axes,axisIdsN:(p.axisIds||[]).length,'
         'valuesN:vk.length,count:p.count,form:p.form,mismatch:p.countMismatch,'
         'axisIds:p.axisIds});'
         '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
print(' ', pal)
try:
    pj = json.loads(pal) if isinstance(pal, str) and pal.startswith('{') else {}
except Exception:
    pj = {}
if pj.get('nullish'):
    # 🔴 2026-12-10 自查修正：不能把 null 一律判 PASS
    #   必须区分两种情形：
    #     A) 该模型本来就没有色轴参数 ⇒ 诚实 null（PASS）
    #     B) 该模型有色轴参数但没挂载上 ⇒ 挂载失败（FAIL）
    #   判据：查该模型的 core 参数里有没有调色板常用的 touch_drag11-14 一族
    probe = ev('(function(){try{'
               'var m=window.__l2ModelRef&&window.__l2ModelRef();'
               'var core=m&&m.internalModel&&m.internalModel.coreModel;'
               'if(!core||!core.getParameterIndex) return JSON.stringify({err:"no-core"});'
               'var names=["touch_drag11","touch_drag12","touch_drag13","touch_drag14"];'
               'var hit=0;'
               'for(var i=0;i<names.length;i++){'
               '  if(core.getParameterIndex(names[i])>=0) hit++;'
               '}'
               'return JSON.stringify({axisParams:hit,mounted:window.__l2PaletteMountedFor||null});'
               '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
    print('  null 归因探针:', probe)
    try:
        import json as _j2
        qj = _j2.loads(probe) if isinstance(probe, str) and probe.startswith('{') else {}
    except Exception:
        qj = {}
    axis_n = qj.get('axisParams', 0)
    if axis_n and axis_n > 0:
        chk('palette 挂载失败（该模型有 %d 个色轴参数但 palette=null）' % axis_n,
            False, 'mounted=%r axisParams=%r' % (qj.get('mounted'), axis_n))
    else:
        chk('palette 诚实 null（该模型无 touch_drag11-14 类色轴参数）', True,
            'axisParams=0 mounted=%r' % qj.get('mounted'))
elif 'err' not in pj:
    chk('palette① axes===axisIds 长度', pj.get('axes') == pj.get('axisIdsN'),
        'axes=%r ids=%r' % (pj.get('axes'), pj.get('axisIdsN')))
    chk('palette② count===values 键数', pj.get('count') == pj.get('valuesN'),
        'count=%r values=%r' % (pj.get('count'), pj.get('valuesN')))
    chk('palette③ countMismatch===false', pj.get('mismatch') is False)
    chk('palette④ form==="full"', pj.get('form') == 'full')

    # 阴性：不存在的轴 cycle
    print()
    print('=== palette.cycle 阴性 ===')
    cy = ev('(function(){try{'
            'var s=window.__l2HudCollect();var p=s.palette;'
            'var ids=p.axisIds||[];'
            'var before=JSON.stringify(p.values);'
            'var r1=p.cycle("__NO_SUCH_AXIS__");'
            'var s2=window.__l2HudCollect();'
            'var mid=JSON.stringify(s2.palette?s2.palette.values:{});'
            'return JSON.stringify({noAxisRet:r1,unchanged:(before===mid)});'
            '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print(' ', cy)
    try:
        cj = json.loads(cy) if isinstance(cy, str) and cy.startswith('{') else {}
    except Exception:
        cj = {}
    if 'err' not in cj:
        chk('palette⑤ 阴性：不存在的轴不改变 values',
            cj.get('unchanged') is True, str(cj.get('unchanged')))

try:
    ws[0].close()
except Exception:
    pass

print()
print('=' * 70)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 70)
sys.exit(0 if fail == 0 else 1)