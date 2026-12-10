"""批 14 盘点：HUD 各组在真页面的实际状态。

## 目的
```
用户要求「HUD 12 组」。代码里 collect() 返回：
  machine / motion / state / diff / tap / view / override / paramList / play / palette  （10 个真组）
  + zones / carried / rings / dots （4 个占位，各为 []）
  + t / skinKey / group （元数据，不算组）

=> 到底算几组？占位算不算？
=> 必须实测每组的**载荷**，不能只数 key
```

## 判据
```
每组输出：字段名 / 类型 / 是否为空 / 载荷摘要
=> 空数组的占位组标为「未实现」
```


## ⚠️ 本脚本是**清单工具，不是验证**
```
不做断言、不断言真伪、退出码恒 0（除非环境不可用）。
它的输出需要人读，不能当"通过"的凭据。
若要看真正的验证，请跑 verify_*.py。
```
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import urllib.request  # noqa: E402

MODEL = 'aerbien_3'
PAGE = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL


def find_page():
    for p in [9785, 9222, 9333]:
        try:
            with urllib.request.urlopen(
                    'http://127.0.0.1:%d/json/list' % p, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            for t in lst:
                if t.get('type') == 'page' and not str(t.get('url', '')).startswith('edge://'):
                    return p, t
        except Exception:
            continue
    return None, None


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
            return '__EXC__'
        return res.get('result', {}).get('value')

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


port, t = find_page()
if not t:
    print('无 CDP')
    sys.exit(2)
c = Conn(t['webSocketDebuggerUrl'])
try:
    c.cmd('Network.enable')
    c.cmd('Network.setCacheDisabled', {'cacheDisabled': True})
    if MODEL not in str(c.ev('location.href')):
        c.cmd('Page.navigate', {'url': PAGE + '&v=' + str(int(time.time()))})
        for _ in range(55):
            time.sleep(1)
            try:
                if MODEL in str(c.ev('location.href')):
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
            # 🔴 2026-12-10 审核修：补 __l2Behavior(skinKey) 检查
            #   zones/carried 依赖异步 loadL2dBehavior ⇒ 不含它会在冷启动读到 0
            if c.ev('typeof window.__l2HudCollect') == 'function' and \
               c.ev('!!(window.__l2ModelRef&&window.__l2ModelRef())') is True and \
               c.ev('(function(){try{var s=window.__l2HudCollect();'
                    'return !!(s&&window.__l2Behavior&&window.__l2Behavior(s.skinKey))}'
                    'catch(e){return false}})()') is True:
                ready = True
                break
        except Exception:
            pass
        if i == 10 and not ready:
            c.ev(CUT)
    print('就绪:', ready)
    if not ready:
        raise SystemExit(1)

    print()
    print('=== __l2HudCollect() 全部字段 ===')
    r = c.ev('(function(){try{'
             'var s=window.__l2HudCollect();'
             'if(!s) return JSON.stringify({err:"null"});'
             'var o={};'
             'for(var k in s){'
             '  var v=s[k];'
             '  var ty=Object.prototype.toString.call(v);'
             '  var n=null;'
             '  if(Array.isArray(v)) n=v.length;'
             '  else if(v&&typeof v==="object") n=Object.keys(v).length;'
             '  o[k]={ty:ty,n:n,sample:String(JSON.stringify(v)).slice(0,60)};'
             '}'
             'return JSON.stringify(o);'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,80)})}})()')
    d = {}
    try:
        d = json.loads(r or '{}')
    except Exception:
        pass

    if 'err' in d:
        print('  出错:', d['err'])
    else:
        # 分类：元数据 / 真组 / 空占位
        META = {'t', 'skinKey', 'group'}
        EMPTY_OK = {'zones', 'carried', 'rings', 'dots'}
        real, empty, meta = [], [], []
        for k in sorted(d.keys()):
            v = d[k]
            n = v.get('n')
            if k in META:
                meta.append((k, v))
            elif k in EMPTY_OK and (n == 0):
                empty.append((k, v))
            elif n == 0:
                empty.append((k, v))
            else:
                real.append((k, v))

        print()
        print('--- 有载荷的组（%d 个）---' % len(real))
        for k, v in real:
            print('  %-12s %-18s n=%-4s %s' % (k, v['ty'], v['n'], v['sample'][:46]))

        print()
        print('--- 空（占位 / 未实现，%d 个）---' % len(empty))
        for k, v in empty:
            print('  %-12s %-18s n=%s' % (k, v['ty'], v['n']))

        print()
        print('--- 元数据（不计入组，%d 个）---' % len(meta))
        for k, v in meta:
            print('  %-12s %s' % (k, v['sample'][:40]))

        print()
        print('=== 统计 ===')
        print('  有载荷 %d + 空 %d + 元数据 %d = %d' % (len(real), len(empty), len(meta), len(d)))
        print('  「组」的定义若只算有载荷的：**%d 组**' % len(real))
        print('  若把空占位也算：%d 组' % (len(real) + len(empty)))
finally:
    c.close()