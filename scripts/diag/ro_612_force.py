#!/usr/bin/env python3
"""只读：#3 最终判定 —— 用「鞋件组合」判断到底几只鞋在切。

## 鞋件语义（据 `ro_idle_vs_idle9.py` 实测）
```
穿鞋态: 194=1 195=1  (左鞋)
脱鞋态: 468=1 840=1  (光脚)
第二只鞋: 612        （只在 Param352=1 时可见）
```
⇒ 「一只鞋」= 194/195/468/840 在切，612 不动
⇒ 「两只鞋」= 上述之外 **612 也在切**

## 要回答
`idle` 下点 ShoseOff，612 不动是因为 `Param352=0`（变体构图参数）。
**那么「本该两只」的依据是什么？**
- 若真源 `ship_l2d.json` 只映射 ShoseOff 一个参数 ⇒ 游戏也这样 ⇒ 我们是对的
- 若真源另有机制（如一区多参数 / relation / 动作曲线）⇒ 我们要实现

## 已证（§261）
`ougen_8` 的 `TouchDrag17` 在 `ship_l2d.json` 里**只有 1 条**映射：`ShoseOff`
`Param352` 在全库 lua 里 **0 命中**、在 `ship_l2d.json` 里**无行**

## 本脚本：把「612 在 idle 下能否被任何参数打开」扫一遍
`Param352` 是唯一能打开 612 的（§193 已证「全 582 参数扫描，只有它」）。
⇒ 那么在 `idle` 下把 `Param352` 打开，612 会出现吗？
   - 会 ⇒ 问题是「谁该打开它」
   - 不会 ⇒ `idle` 构图里根本没画 612（数据层如此）
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'p612')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle')
    ap.add_argument('--port', type=int, default=10172)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2

    mid = [0]

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'只读：{a.pose} 下暴力打开 Param352，612 会出现吗？（{a.model}）')
    print('=' * 94)

    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(3.0)
    # 冻结 motion，避免曲线把我们写的值覆盖掉
    ev("""(function(){
      const m=window.__l2ModelRef(), im=m.internalModel, mm=im.motionManager, d=[];
      try{ if(mm&&mm.groups){ if(!mm.__b) mm.__b=mm.groups.idle; mm.groups.idle='__hz_frozen__'; d.push(1);} }catch(e){}
      try{ mm.queueManager.stopAllMotions(); d.push(2); }catch(e){}
      return d.join(',');
    })()""", 30)
    time.sleep(1.5)

    def read612():
        return ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const o={};
          for(const i of [194,195,468,840,612,837,841]){
            try{ o[i]=+c.getDrawableOpacity(i).toFixed(3); }catch(e){}
          }
          return JSON.stringify(o);
        })()""", 25)

    print(f'\n【① 基线（冻结后）】{read612()}')

    print(f'\n【② 写 Param352=1（同时写 _savedParameters，避开复原）】')
    r = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const i=c.getParameterIndex('Param352');
      try{ c.setParameterValueById('Param352', 1); }catch(e){}
      try{ if(c._savedParameters && i>=0) c._savedParameters[i]=1; }catch(e){}
      try{ c.update(); }catch(e){}
      return +c.getParameterValueByIndex(i);
    })()""", 25)
    print(f'  写入返回: {r}')
    for k in range(3):
        time.sleep(0.35)
        print(f'  +{(k+1)*350}ms {read612()}')

    print(f'\n【③ 再写 ShoseOff=1（脱鞋）】')
    ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const i=c.getParameterIndex('ShoseOff');
      try{ c.setParameterValueById('ShoseOff', 1); }catch(e){}
      try{ if(c._savedParameters && i>=0) c._savedParameters[i]=1; }catch(e){}
      try{ c.update(); }catch(e){}
      return 1;
    })()""", 25)
    for k in range(3):
        time.sleep(0.35)
        print(f'  +{(k+1)*350}ms {read612()}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · ② 若 612 从 0 变 1 ⇒ **Param352 在 idle 下也能打开 612**
     ⇒ 「谁该打开它」是产品层决策（真源没配）⇒ 可以按用户需求联动
  · ② 若 612 仍 0 ⇒ idle 构图里 612 根本不可见（数据层如此）⇒ 无法「两只鞋」
  · ③ 若 612 随 ShoseOff 变 ⇒ 612 主要受 ShoseOff 控制''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
