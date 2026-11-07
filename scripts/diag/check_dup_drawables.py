#!/usr/bin/env python3
"""S691 审核 P0-②：aersasi_3 抽 5 个不可达区，查 drawable 索引是否重复。

## 审核的判据
```
aersasi_3 有 67 keys（数据不缺），但 67 hitarea vs moc3 只有 19 个 touch 参数，
区号高到 TouchIdle46
⇒ 若多个区指向**同一组 drawable 索引** ⇒ "重复标记"确认
  ⇒ 覆盖率分母应按**去重后的 drawable 组**算，不是按区名算
⇒ 若各指向不同 drawable ⇒ 才真是"停放在画外"
```

## 本脚本
```
① 取 aersasi_3 全部 hitarea 的 drawable 索引
② 统计索引重复情况（多少区共用同一索引）
③ 抽 5 个不可达区，报它们的 idx 与 vx
```
"""
import collections
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'aersasi_3'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13300
    prof = os.path.join(ROOT, '.diag', 's691_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
                      URL + '?ship=' + MODEL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def ev(expr, t=180):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    ALL = """(()=>{try{
      const app=l2State.app, mdl=app.stage.children[0], im=mdl.internalModel;
      const core=im.coreModel, ppu=im.pixelsPerUnit;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const wrap=document.getElementById('l2wrap'), rect=wrap.getBoundingClientRect();
      const out=[];
      for(const a of (im.settings.hitAreas||[])){
        const nm=String(a.Name);
        let idx=-1; try{ idx=core.getDrawableIndex(a.Id); }catch(e){}
        let vx=null, vy=null, inView=null;
        if(idx>=0){
          const p=core.getDrawableVertexPositions(idx);
          if(p&&p.length){
            let sx=0,sy=0,n=0;
            for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
            vx=sx/n; vy=sy/n;
            const g=mdl.toGlobal(new PIXI.Point((vx+cux/2)*ppu,(cuy/2-vy)*ppu));
            inView=(g.x>=0&&g.x<=rect.width&&g.y>=0&&g.y<=rect.height);
          }
        }
        out.push({n:nm, Id:String(a.Id), idx:idx,
                  vx:(vx===null?null:+vx.toFixed(2)),
                  vy:(vy===null?null:+vy.toFixed(2)), inView:inView});
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()"""
    r = ev(ALL, 45)
    try:
        areas = json.loads(r)
    except Exception:
        print('  取数据失败: %s' % str(r)[:200])
        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        return 3

    print('')
    print('=' * 94)
    print('S691 %s：%d 个 hitarea 的 drawable 索引分布' % (MODEL, len(areas)))
    print('=' * 94)

    by_idx = collections.defaultdict(list)
    for a in areas:
        by_idx[a['idx']].append(a['n'])

    dup = {k: v for k, v in by_idx.items() if len(v) > 1}
    uniq = {k: v for k, v in by_idx.items() if len(v) == 1 and k >= 0}
    bad = [a for a in areas if a['idx'] < 0]
    print('  不同 drawable 索引数: %d' % len([k for k in by_idx if k >= 0]))
    print('  ❗ **多区共用同一索引** 的组数: %d' % len(dup))
    print('  独享索引的区数: %d' % sum(len(v) for v in uniq.values()))
    print('  无效索引（idx<0）: %d' % len(bad))
    print('')
    print('  共用同索引的组（前 15）:')
    for k, v in sorted(dup.items(), key=lambda x: -len(x[1]))[:15]:
        print('    idx=%-6s 被 %d 个区共用: %s' % (k, len(v), ', '.join(v[:6])))

    # 视口统计
    inv = [a for a in areas if a['inView']]
    outv = [a for a in areas if a['inView'] is False]
    print('')
    print('  视口内 %d / 视口外 %d / 无法测 %d' % (len(inv), len(outv), len(bad)))

    # 抽 5 个不可达区
    print('')
    print('  抽 5 个不可达区（审核 P0-② 的判据）:')
    picks = outv[:5]
    for a in picks:
        same = by_idx.get(a['idx']) or []
        print('    %-18s idx=%-6s vx=%-12s 该 idx 被 %d 个区共用: %s'
              % (a['n'], a['idx'], a['vx'], len(same), ', '.join(same[:5])))

    # 结论
    print('')
    print('=' * 94)
    dup_area_n = sum(len(v) for v in dup.values())
    if dup_area_n > len(areas) * 0.3:
        print('⇒ **%d/%d 个区属于「多区共用同一 drawable」⇒ "重复标记"确认**'
              % (dup_area_n, len(areas)))
        print('   覆盖率分母应改为「去重后的 drawable 组数」= %d'
              % len([k for k in by_idx if k >= 0]))
    else:
        print('⇒ 共用比例 %d/%d 不高 ⇒ 多数区各指向不同 drawable'
              % (dup_area_n, len(areas)))
        print('   ⇒ 视口外区更可能是「停放在画外」，需另找原因（如换装形态）')
    print('=' * 94)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())