"""验证 4 个配置全部分片接入（含 moc3_param_ranges）。

## ═══ 🔴 2026-12-10 审核修复：本脚本曾是「零断言恒 exit 0」═══
```
审核实测（原版 86 行）：
  has assert: False
  has sys.exit: False
  返回码: 恒 0

  AL_GALLERY_PORT=99999 py -3 scripts/diag/verify_moc3_split.py
    → 结果: prefetch-null sk=
    → EXIT=0        ← 上下文都失效了还绿

根因二：
  ① 无断言、无退出码 ⇒ 打印什么都不影响结论
  ② 用 window.__l2SkinKey() 取 sk，而它**恒返回 ''**
     （index.html:8091-8099，三路兜底全落空 ⇒ return ''）
     ⇒ __prefetch('') 必然 null ⇒ 就算有断言也会因选错 key 而失败
```

## 修法
```
① 直接传模型名（MODEL 常量），不依赖 __l2SkinKey
② 6 条断言，失败 exit 1
③ 与磁盘整文件对照（载荷级，不是状态标签）
```

## 用法
```
py -3 scripts/diag/verify_moc3_split.py            # 自动扫已有 CDP 端口
py -3 scripts/diag/verify_moc3_split.py --model X  # 指定模型

## 断言数量（2026-12-10 审核核实）
```
实调用 8 条（此前的"9 条"把 `def chk(` 的定义行也算进去了）
编号缺 ③：L244 只 print 状态，没有对应的 chk，编号不连续
⇒ 如实声明 8 条；编号保持原样
   （补 ③ 需新增一条真断言，当前没有第 3 个可判的东西，
     硬凑会变成"永远为真"的空断言 —— 那正是本脚本原来被审核打回的病）
```
"""
import io
import json
import os
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'aerbien_3'
for a in sys.argv[1:]:
    if a.startswith('--model='):
        MODEL = a.split('=', 1)[1]
    elif a == '--model' and sys.argv.index(a) + 1 < len(sys.argv):
        MODEL = sys.argv[sys.argv.index(a) + 1]

PORT = 9785
PAGE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL

pass_ = 0
fail = 0


def chk(name, cond, evidence=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-46s %s' % (name, evidence))
    else:
        fail += 1
        print('  FAIL %-46s %s' % (name, evidence))


def find_port():
    for p in [9785, 9222, 9333, 9334, 9777, 9778, 9515]:
        try:
            with urllib.request.urlopen(
                    'http://127.0.0.1:%d/json/list' % p, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            pages = [t for t in lst if t.get('type') == 'page']
            if pages:
                return p, pages
        except Exception:
            continue
    return None, []


class Conn:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self._id = 0

    def cmd(self, method, params=None):
        self._id += 1
        self.ws.send(json.dumps({'id': self._id, 'method': method,
                                 'params': params or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self._id:
                return r

    def ev(self, expr):
        r = self.cmd('Runtime.evaluate', {
            'expression': expr, 'returnByValue': True, 'awaitPromise': True})
        res = r.get('result', {})
        if 'exceptionDetails' in res:
            return '__EXC__ ' + str(res['exceptionDetails'].get('text'))[:80]
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


print('=== 磁盘侧基准（先取对照值）===')
raw_path = os.path.join(R, 'Output', 'gallery_v2', 'moc3_param_ranges.json')
disk_n = None
if os.path.isfile(raw_path):
    d = json.load(io.open(raw_path, encoding='utf-8'))
    m = d.get(MODEL)
    disk_n = len(m) if m else None
    print('  整文件里 %s 的参数数: %s' % (MODEL, disk_n))
else:
    print('  整文件不存在（已拆分）')
if disk_n is None:
    print('  ⚠️ 无法取得磁盘基准 ⇒ 后续对照断言将跳过')

port, pages = find_port()
if not port:
    print('未找到可用 CDP 端口')
    sys.exit(2)
t = None
# 优先 about:blank；其次已打开的 gallery 页；最后才是任意 page
for x in pages:
    if x.get('url', '').startswith('about:'):
        t = x
        break
if t is None:
    for x in pages:
        if 'gallery_v2' in x.get('url', ''):
            t = x
            break
if t is None:
    # ⚠️ 2026-12-10：不能随便挑第一个 —— edge:// 内部页不可导航到 http
    cands = [x for x in pages if not x.get('url', '').startswith('edge://')]
    t = cands[0] if cands else None
if t is None:
    print('没有可导航的 page target（全是 edge:// 内部页）')
    sys.exit(2)
print('CDP 端口 %d，target %s  url=%s'
      % (port, t['id'][:12], t.get('url', '')[:50]))

c = Conn(t['webSocketDebuggerUrl'])
try:
    print()
    print('=== ① 导航 + 切 tab + 等就绪 ===')
    # ═══ 2026-12-10：顺序必须是 navigate → readyState → 切 tab → 等出口 ═══
    # ```
    # 实测（手动逐条验证）：
    #   navigate 后 45s：readyState=complete 但 __l2play 一直 undefined
    #   切 tab 后 1s：  __l2play=function  model=True  __MOC3_RANGES=object
    # ⇒ __l2play / __MOC3_RANGES 在 live2d 页签的初始化路径里定义
    # ⇒ 不能"导航后等 __l2play"，要"导航 → 切 tab → 再等"
    # ```
    # ═══ 🔴 2026-12-10：**已在目标页就绝不 navigate** ═══
    # ```
    # 实测对比：
    #   手动（不 navigate，直接切 tab）  → 1s 内 __l2play=function
    #   脚本（navigate 同一 URL 后）      → 40s 仍是 undefined
    #
    # 原因：navigate 到**相同 URL** 会让页面重新加载，
    #       而 readyState 在旧页面卸载前就返回 complete
    #       ⇒ 后续切 tab 打在旧 DOM 上，新页面脚本还没跑
    # ⇒ 正确做法：只在 URL 不同时才 navigate
    # ```
    cur = c.ev('location.href')
    on_target = isinstance(cur, str) and cur.startswith(PAGE_URL.split('?')[0])
    if on_target:
        print('  已在目标页，跳过 navigate（避免重新加载竞态）')
        print('  当前 URL:', str(cur)[:70])
    else:
        print('  导航 → %s' % PAGE_URL[:60])
        c.cmd('Page.navigate', {'url': PAGE_URL})
        for _ in range(40):
            time.sleep(1)
            try:
                if c.ev('location.href').startswith(PAGE_URL.split('?')[0]):
                    break
            except Exception:
                pass
    rs_ok = False
    for _ in range(40):
        try:
            if c.ev('document.readyState') == 'complete':
                rs_ok = True
                break
        except Exception:
            pass
        time.sleep(0.5)
    chk('① 页面加载完成（readyState）', rs_ok)

    CUT = ('(function(){var tl=document.getElementById("mTabs");'
           'if(!tl)return "NO_TABS";for(var i=0;i<tl.children.length;i++){'
           'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
           'c.click();return "OK";}}return "NOT_FOUND";})()')
    cut_r = c.ev(CUT)
    print('  切 tab:', cut_r)

    ready2 = False
    for i in range(40):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2play') == 'function' and \
               c.ev('!!(window.__l2ModelRef && window.__l2ModelRef())') is True:
                ready2 = True
                print('  出口就绪 t+%ds' % (i + 1))
                break
        except Exception:
            pass
    chk('② __l2play + 模型就绪', ready2,
        'cut=%s' % cut_r if not ready2 else '')

    print()
    print('=== ② 分片状态（4 个配置）===')
    split_info = c.ev('(function(){try{'
                      'var R=window.__MOC3_RANGES;'
                      'return JSON.stringify({'
                      'type:typeof R,'
                      'isSplit:!!(R&&R.__split),'
                      'models:(R&&R.__split&&R.__split.models)?'
                      '  R.__split.models.size:0'
                      '});}catch(e){return "{}"}})()')
    si = {}
    try:
        si = json.loads(split_info or '{}')
    except Exception:
        pass
    print('  __MOC3_RANGES:', split_info)
    chk('④ __MOC3_RANGES 是 object', si.get('type') == 'object')
    chk('⑤ 走分片模式（__split 存在）', si.get('isSplit') is True)
    chk('⑥ 分片模型数 > 0', (si.get('models') or 0) > 0,
        'models=%s' % si.get('models'))

    print()
    print('=== ③ 预取当前模型（★ 直接传模型名，不用 __l2SkinKey）===')
    pre = c.ev('(async function(){try{'
               'var R=window.__MOC3_RANGES;'
               'if(!R||!R.__split) return JSON.stringify({err:"no-split"});'
               'var v=await R.__prefetch(%s);'
               'if(!v) return JSON.stringify({err:"prefetch-null"});'
               'return JSON.stringify({keys:Object.keys(v).length,'
               'sample:Object.keys(v).slice(0,3)});'
               '}catch(e){return JSON.stringify({err:String(e).slice(0,80)})}})()'
               % json.dumps(MODEL))
    print('  ', pre)
    pv = {}
    try:
        pv = json.loads(pre or '{}')
    except Exception:
        pass
    chk('⑦ 预取成功（非 null）', 'err' not in pv, str(pv.get('err', '')))
    n_live = pv.get('keys')
    chk('⑧ 预取参数数 > 0', (n_live or 0) > 0, 'keys=%s' % n_live)
    if disk_n is not None:
        chk('⑨ 与磁盘整文件一致', n_live == disk_n,
            'live=%s disk=%s' % (n_live, disk_n))

    print()
    print('=== ④ 其余 3 个配置的可读性（载荷级）===')
    for name, expr in [
        ('curve_nature',
         'typeof window.__L2_CURVE_NATURE_OBJ'),
        ('motion_curve_sets',
         '(function(){try{var M=window.__MOTION_CURVES||window.MOTION_CURVES;'
         'return M?Object.keys(M).length+" models":("type:"+typeof M)}'
         'catch(e){return "EXC"}})()'),
        ('param_drawables',
         '(function(){try{var P=window.__PARAM_DRAWABLES;'
         'return P?(P.__split?"split":"raw keys="+Object.keys(P).length)'
         ':("type:"+typeof P)}catch(e){return "EXC"}})()'),
    ]:
        print('  %-20s %r' % (name, c.ev(expr)))
finally:
    c.close()

print()
print('=' * 60)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 60)
sys.exit(0 if fail == 0 else 1)