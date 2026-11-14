"""定位：谁每帧以 prio=30 写 touch_drag28。

## 已确证
```
__l2ExecDump()['touch_drag28'] = {val:-30, prio:30}
⇒ 每帧有东西用 P_STATE(30) 写它 ⇒ 压过拖动的 P_REL(26)
__l2RevertIdleDbg().applied = 0  ⇒ revert_idle_index 那段没在跑
不在 actionStatePins / costumePins 里
```

## 本探针
包 `window.__l2ParamExecPut`，记录**所有**对 touch_drag28 的写入及其调用栈，
用 JSON.stringify 安全传递（避免之前的引号转义错误）。
"""
import io
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODEL = 'feiteliekaer_4'
TARGET = 'touch_drag28'

HOOK_JS = """
(function(){
  try{
    if(window.__wqHooked) { window.__wq = []; return 'reset'; }
    var orig = window.__l2ParamExecPut;
    if(typeof orig !== 'function') return 'NO_EXIT';
    window.__wq = [];
    window.__l2ParamExecPut = function(pid, v, prio){
      try{
        if(String(pid) === TARGET_NAME){
          var st = (new Error()).stack || '';
          var lines = st.split('\\n').slice(2, 6);
          window.__wq.push({p:prio, v:v, st:lines});
          if(window.__wq.length > 12) window.__wq.shift();
        }
      }catch(e){}
      return orig(pid, v, prio);
    };
    window.__wqHooked = 1;
    return 'hooked';
  }catch(e){ return 'ERR ' + e; }
})()
""".replace('TARGET_NAME', json.dumps(TARGET))


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='who30')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.5)
        print('hook:', pg.ev(HOOK_JS))
        pg.ev("window.__l2play&&window.__l2play('idle17')")
        time.sleep(2.0)
        raw = pg.ev("JSON.stringify(window.__wq || [])")
        try:
            rows = json.loads(raw)
        except Exception:
            print('原始返回:', str(raw)[:400])
            return 1
        print('1.5s 内对 %s 的写入共 %d 条（只留最近 12）' % (TARGET, len(rows)))
        for r in rows:
            print('  prio=%-3s v=%-8s' % (r.get('p'), round(r.get('v'), 3)
                                          if isinstance(r.get('v'), (int, float)) else r.get('v')))
            for s in (r.get('st') or [])[:3]:
                print('      %s' % s[:110])
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
