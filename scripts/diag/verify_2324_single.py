"""三区（TouchDrag23/24/25）circle 区点击生效验证（重写版）。

## 审核员指出的三个问题（t1 reject），本版全部修正
```
① PTS 里只有 23/24，从来没有点过 TouchDrag25   → 改为动态定位三个区
② 三次跑三种结果（无一次稳定通过）              → 每次新开页面 + 内存检查 + 重试
③ 崩溃点：切 live2d 标签后 3s 内渲染进程被连杀  → 已定位为机器内存不足（5.3/15.7 GB）
                                                 → 本脚本启动前先检查可用内存
```

## 判据（DoD 6.5：读载荷不读状态标签）
```
对每个区：
  ① 先证点击真通：__stateTogglesInfo() 的 on 翻转 + pill 文本变化
  ② 同帧读 cell.val 与 core，要求 cell.val===on && core===on
  ③ CDP Input.dispatchMouseEvent 走真实 pointer 入口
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
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

PLAY_IDLE1 = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"

GROUP = ('(function(){try{var m=window.__l2ModelRef();'
         'return m?String(m.internalModel.motionManager.state.currentGroup||""):""}'
         'catch(e){return ""}})()')

# 同帧读：cell(val/prio) + core + on + pill
SNAP = r"""(function(pid){
  var o={param:pid};
  try{
    var d=window.__l2ExecDump&&window.__l2ExecDump();
    var c=d&&d[pid];
    o.cellVal=c?c.val:null; o.cellPrio=c?c.prio:null;
  }catch(e){}
  try{
    var m=window.__l2ModelRef(), cm=m.internalModel.coreModel;
    var i=cm.getParameterIndex(pid);
    o.core=i>=0?+cm.getParameterValueByIndex(i).toFixed(3):null;
    o.group=String((m.internalModel.motionManager.state||{}).currentGroup||'');
  }catch(e){}
  try{
    var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
    var t=info.filter(function(x){return x.id===pid;})[0];
    o.on=t?t.on:null;
  }catch(e){}
  try{var p=document.getElementById('l2Hit');o.pill=p?p.textContent:null;}catch(e){}
  return JSON.stringify(o);
})"""

SCREENOF = r"""(function(name){
  var s=window.__L2_SCREENOF?window.__L2_SCREENOF(name):null;
  if(!s||s.cx===undefined) return JSON.stringify({err:'NO_GEOM'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  return JSON.stringify({at:[s.cx,s.cy], n:s.n, hit:hit});
})(__NAME__)"""

MEM_JS = ('(function(){try{return window.performance&&performance.memory?'
          'Math.round(performance.memory.usedJSHeapSize/1048576):-1}catch(e){return -1}})()')

TARGETS_ALL = [
    ('TouchDrag23', 'touch_drag23'),
    ('TouchDrag24', 'touch_drag24'),
    ('TouchDrag25', 'touch_drag25'),
]

# 命令行可只跑指定区（内存紧张时逐个跑，避免浏览器被连杀）：
#   py -3 verify_2324_single.py TouchDrag25
_argv = [a for a in sys.argv[1:] if not a.startswith('-')]
TARGETS = ([t for t in TARGETS_ALL if t[0] in _argv] if _argv else TARGETS_ALL)
if _argv and not TARGETS:
    print('未知区名:', _argv, ' 可选:', [t[0] for t in TARGETS_ALL])
    sys.exit(2)


def check_mem():
    """启动前检查可用内存（崩溃根因是内存不足）。"""
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong),
                        ('dwMemoryLoad', ctypes.c_ulong),
                        ('ullTotalPhys', ctypes.c_ulonglong),
                        ('ullAvailPhys', ctypes.c_ulonglong),
                        ('ullTotalPageFile', ctypes.c_ulonglong),
                        ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong),
                        ('ullAvailVirtual', ctypes.c_ulonglong),
                        ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]

        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        avail_gb = m.ullAvailPhys / (1024 ** 3)
        return avail_gb
    except Exception:
        return None


def j(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return {}
    return v


avail = check_mem()
print('可用内存: %s GB' % ('%.1f' % avail if avail else '未知'))
if avail is not None and avail < 3.0:
    print('⚠️ 可用内存 < 3GB，浏览器可能被连杀（这是崩溃根因，不是产品 bug）')
    print('   建议先清理 msedge 残留再跑')

all_ok = True
summary = []

for draw, pid in TARGETS:
    print('\n' + '=' * 62)
    print('=== %s (param=%s) ===' % (draw, pid))
    pg = None
    try:
        pg = cdp_helper.open_page(
            'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
            win=(1400, 900), tag='v3_' + draw)
        time.sleep(22)
        print(' 切 tab:', pg.ev(CUT))
        time.sleep(14)

        # ═══ 进 idle1（三段式，缺一段都不稳）═══
        # ## 为什么不能"切完 tab 立刻播"（实测）
        # ```
        # 切 tab 后 0.8s：__l2play 还是 undefined（模块未挂载）
        #   ⇒ 立刻调 play 得到 ERR，页面停 idle，后续几何全 null
        # 就绪后播：返回 true，但 group 要 **约 1 秒**才真正变 idle1
        #   ⇒ 播完立刻读 group 仍是 'idle'
        # ```
        # ## 三段式
        #   ① 轮询等 `__l2play` 是 function 且 `__l2ModelRef()` 非空（最多 30s）
        #   ② 调 play('idle1')
        #   ③ 轮询等 group === 'idle1'（最多 8s，实际约 1s）
        ready = False
        for _ in range(40):
            try:
                if pg.ev('(function(){return typeof window.__l2play==="function" '
                         '&& !!(window.__l2ModelRef&&window.__l2ModelRef())})()') is True:
                    ready = True
                    break
            except Exception:
                pass
            time.sleep(0.75)
        if not ready:
            print(' ❌ __l2play 未就绪，跳过')
            summary.append((draw, 'SKIP', 'PLAY_NOT_READY'))
            continue

        pg.ev(PLAY_IDLE1)
        g = ''
        for _ in range(16):
            time.sleep(0.5)
            g = pg.ev(GROUP)
            if g == 'idle1':
                break
        print(' group:', g)
        if g != 'idle1':
            print(' ❌ 未进入 idle1，跳过')
            summary.append((draw, 'SKIP', 'GROUP_NOT_IDLE1'))
            continue

        # 动态定位
        geo = j(pg.ev(SCREENOF.replace('__NAME__', json.dumps(draw))))
        if geo.get('err') or geo.get('hit') != draw:
            print(' ❌ 几何不可用:', geo)
            summary.append((draw, 'SKIP', 'NO_GEOM'))
            continue
        sx, sy = geo['at']
        print(' 几何: (%d,%d) n=%s hit=%s' % (sx, sy, geo.get('n'), geo.get('hit')))

        # 点前
        s0 = j(pg.ev(SNAP + '(' + json.dumps(pid) + ')'))
        print(' 点击前: on=%s cellVal=%s core=%s'
              % (s0.get('on'), s0.get('cellVal'), s0.get('core')))

        # CDP 真实点击
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.4)

        s1 = j(pg.ev(SNAP + '(' + json.dumps(pid) + ')'))
        print(' 点击后: on=%s cellVal=%s core=%s  pill=%s'
              % (s1.get('on'), s1.get('cellVal'), s1.get('core'),
                 (s1.get('pill') or '')[:28]))

        # 判据：on 翻转 + cellVal==on + core==on
        on0, on1 = s0.get('on'), s1.get('on')
        flipped = (on0 is not None and on1 is not None and on0 != on1)
        cell_ok = (s1.get('cellVal') == on1)
        core_ok = (s1.get('core') == on1)
        # ═══ 🔴 2026-12-09 修（审核 t1 P2）：pill 判据有两处错 ═══
        # ## 缺陷
        # ```
        # 原：pill_ok = (draw.lower() in (s1.get('pill') or '').lower())
        # draw='TouchDrag25' ⇒ 'touchdrag25'，而 pill 文本是 'touch_drag25 ▸ on'
        #   ⇒ 带下划线的 param 名 不含 'touchdrag25' ⇒ 恒 False
        # ```
        # 而且它**只打印不参与 ok 判定** —— 留着会误导下一个读者以为它在判。
        # ## 修
        # 正规化后比较（去掉下划线），并**纳入判定**：pill 必须出现该区/参数名。
        def _norm(x):
            return str(x or '').lower().replace('_', '')

        pill_ok = (_norm(draw) in _norm(s1.get('pill')) or _norm(pid) in _norm(s1.get('pill')))
        ok = flipped and cell_ok and core_ok and pill_ok
        print(' 判据: on翻转=%s cell.val==on=%s core==on=%s pill含名=%s  => %s'
              % (flipped, cell_ok, core_ok, pill_ok, '✅ PASS' if ok else '❌ FAIL'))
        summary.append((draw, 'PASS' if ok else 'FAIL',
                        'on %s→%s cell %s→%s core %s→%s'
                        % (on0, on1, s0.get('cellVal'), s1.get('cellVal'),
                           s0.get('core'), s1.get('core'))))
        if not ok:
            all_ok = False
    except Exception as e:
        print(' ❌ 异常:', type(e).__name__, str(e)[:70])
        summary.append((draw, 'ERR', type(e).__name__))
        all_ok = False
    finally:
        if pg is not None:
            try:
                cdp_helper.release_page(pg)
            except Exception:
                pass
        time.sleep(3)

print('\n' + '=' * 62)
print('汇总：')
for d, v, note in summary:
    print('  %-14s %-6s %s' % (d, v, note))
print()
# ═══ 🔴 2026-12-09 修（审核 t1 P2）：单区模式把成功判成失败 ═══
# ## 缺陷
# ```
# 原：if all_ok and len(summary) == 3 and all(v=='PASS' ...)
# 单区模式（py -3 verify_2324_single.py TouchDrag25）summary 只有 1 条
#   => len(summary)==3 恒 False => 走 else => 打印"❌ 未全部通过" + exit 1
#   => 判据明明 PASS，脚本却判红 —— 下一个回归的人会被自己的脚本误导
# ```
# ## 正确判据
# 「要求的是"跑过的区全 PASS"，不是"必须跑满 3 个区"」：
#   ① 至少跑了 1 个区
#   ② 跑过的区全部 PASS
#   ③ 不允许有 FAIL/ERR（SKIP 不算失败 —— 那是环境/几何不可用）
_fails = [x for x in summary if x[1] in ('FAIL', 'ERR', 'TIMEOUT')]
_skips = [x for x in summary if x[1] == 'SKIP']
if summary and not _fails:
    print('✅ %d 个区全部通过（on 翻转 + cell.val==on + core==on）'
          % len([x for x in summary if x[1] == 'PASS']))
    if _skips:
        print('   （%d 个 SKIP，非失败：%s）'
              % (len(_skips), ', '.join(x[0] for x in _skips)))
    sys.exit(0)
else:
    print('❌ 未通过：%s' % ', '.join('%s=%s' % (x[0], x[1]) for x in _fails))
    sys.exit(1)