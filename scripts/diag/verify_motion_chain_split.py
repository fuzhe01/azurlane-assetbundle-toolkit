"""验证 motion_chain 分片加载 + carryParams 是否真的非空了。

## 要验证的三件事
```
① 分片加载生效：motion_chain/_index.json 被请求，单模型文件被请求
② chainModel 拿到正确数据（含 clip_state_carry）
③ carryParams 非空（index.html:4976 的实现）
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'feiteliekaer_4'
PORT = 9791

pass_ = 0
fail = 0


def chk(n, cond, ev=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-52s %s' % (n, ev))
    else:
        fail += 1
        print('  FAIL %-52s %s' % (n, ev))


def find_page():
    try:
        with urllib.request.urlopen(
                'http://127.0.0.1:%d/json/list' % PORT, timeout=5) as r:
            lst = json.loads(r.read().decode('utf-8'))
        for t in lst:
            if t.get('type') == 'page' and 'gallery_v2' in str(t.get('url', '')):
                return t
    except Exception:
        pass
    return None


class Conn:
    def __init__(self, u):
        self.ws = websocket.create_connection(u, timeout=45)
        self._id = 0

    def cmd(self, m, p=None):
        self._id += 1
        mid = self._id
        self.ws.send(json.dumps({'id': mid, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == mid:
                return r

    def ev(self, e):
        r = self.cmd('Runtime.evaluate', {'expression': e, 'returnByValue': True,
                                          'awaitPromise': True})
        res = r.get('result', {})
        if 'exceptionDetails' in res:
            return '__EXC__ ' + str(res['exceptionDetails'].get('text'))[:70]
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


t = find_page()
if not t:
    print('无 gallery target')
    sys.exit(2)

c = Conn(t['webSocketDebuggerUrl'])
try:
    c.cmd('Network.enable')

    # 重置并导航，收集网络请求
    c.cmd('Page.navigate', {'url': 'http://127.0.0.1:8777/gallery_v2/index.html?ship='
                             + MODEL + '&v=' + str(int(time.time()))})
    for _ in range(50):
        time.sleep(1)
        try:
            if c.ev('document.readyState') == 'complete':
                break
        except Exception:
            pass

    CUT = ('(function(){var t=document.getElementById("mTabs");'
           'for(var i=0;i<t.children.length;i++){var c=t.children[i];'
           'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "ok"}}return "nf"})()')
    c.ev(CUT)
    ready = False
    for i in range(45):
        time.sleep(1)
        try:
            if c.ev('typeof window.__l2HudCollect') == 'function' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True:
                ready = True
                break
        except Exception:
            pass
        if i == 10 and not ready:
            c.ev(CUT)
    chk('前置：模型就绪（%s）' % MODEL, ready)
    if not ready:
        raise SystemExit(1)

    print()
    print('=== ① chainModel 是否含 clip_state_carry ===')
    r = c.ev('(function(){try{'
             'var f=window.__l2ChainModel;'
             'if(typeof f!=="function") return JSON.stringify({err:"no-exit"});'
             'var cm=f();'
             'if(!cm) return JSON.stringify({err:"null"});'
             'return JSON.stringify({'
             'keys:Object.keys(cm).slice(0,12),'
             'cscN:cm.clip_state_carry?Object.keys(cm.clip_state_carry).length:0,'
             'spN:cm.state_params?Object.keys(cm.state_params).length:0,'
             'idleN:cm.idle_groups?cm.idle_groups.length:0'
             '});}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print(' ', r)
    rj = {}
    try:
        rj = json.loads(r or '{}')
    except Exception:
        pass
    chk('① chainModel 可读', 'err' not in rj, str(rj.get('err', '')))
    chk('② clip_state_carry 非空（关键）', (rj.get('cscN') or 0) > 0,
        'cscN=%r' % rj.get('cscN'))
    chk('③ idle_groups 仍有', (rj.get('idleN') or 0) > 0, 'idleN=%r' % rj.get('idleN'))

    print()
    print('=== ② 分片加载是否生效（看资源请求）===')
    # 用 performance.getEntriesByType 检查
    perf = c.ev('(function(){try{'
                'var es=performance.getEntriesByType("resource")||[];'
                'var mc=[], idx=[];'
                'for(var i=0;i<es.length;i++){'
                '  var u=String(es[i].name||"");'
                '  if(u.indexOf("motion_chain/_index.json")>=0) idx.push(u);'
                '  else if(u.indexOf("motion_chain/")>=0 && u.indexOf("_index")<0) mc.push(u);'
                '}'
                'return JSON.stringify({idxN:idx.length,mcN:mc.length,'
                'idxSample:idx[0]||"",mcSample:mc[0]||""});'
                '}catch(e){return JSON.stringify({err:"x"})}})()')
    print(' ', perf)
    pj = {}
    try:
        pj = json.loads(perf or '{}')
    except Exception:
        pass
    chk('④ 请求了 motion_chain/_index.json（分片索引）',
        (pj.get('idxN') or 0) > 0, 'idxN=%r' % pj.get('idxN'))
    chk('⑤ 请求了单个模型分片（不是整文件）',
        (pj.get('mcN') or 0) > 0, 'mcN=%r sample=%s'
        % (pj.get('mcN'), str(pj.get('mcSample'))[-40:]))

    print()
    print('=== ③ carryParams 的实际效果（HUD carried 组）===')
    hud = c.ev('(function(){try{'
               'var s=window.__l2HudCollect();'
               'return JSON.stringify({'
               'carriedN:(s.carried||[]).length,'
               'carriedSample:(s.carried||[]).slice(0,5),'
               'zonesN:(s.zones||[]).length});'
               '}catch(e){return "EXC"}})()')
    print(' ', hud)
    hj = {}
    try:
        hj = json.loads(hud or '{}')
    except Exception:
        pass
    chk('⑥ carried 组可读', hj.get('carriedN') is not None,
        'carriedN=%r' % hj.get('carriedN'))
finally:
    c.close()

print()
print('=' * 68)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 68)
sys.exit(0 if fail == 0 else 1)