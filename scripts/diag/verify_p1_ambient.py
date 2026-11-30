#!/usr/bin/env python3
"""P1-1 判据：氛围层（effect 组常驻叠加）真的在写参数。

阳性：加载后 effect 曲线的参数随时间变化（多点采样不全等）
阴性：`__l2AmbientOn=false` 时那些参数应停止变化（证明是本层在写）
阴性2：无 effect 数据的模型不应崩（静默降级）
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

MODEL = sys.argv[1] if len(sys.argv) > 1 else 'adaerbote_2'
pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL,
                          win=(1400, 1000), tag='ambv')
time.sleep(15)

SAMPLE = """
(()=>{try{
  const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
  const dbg=window.__l2AmbientDbg||{};
  const out={dbg:dbg, vals:{}};
  // 取 effect 曲线里前几个 Parameter 参数
  const cur=window.__l2AmbientPids||null;
  const names=cur||[];
  for(const nm of names){ const i=c.getParameterIndex(nm);
    if(i>=0) out.vals[nm]=+c.getParameterValueByIndex(i).toFixed(4); }
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e)})}})()
"""

# 从曲线的 Pid 列表取样（页面里没直接暴露，退而用已知参数 + dbg）
dbg = json.loads(pg.ev("String(JSON.stringify(window.__l2AmbientDbg||{}))") or '{}')
print('ambient dbg:', json.dumps(dbg, ensure_ascii=False))

checks = {}
checks['effect 组被识别'] = bool(dbg.get('groups'))
checks['曲线已加载'] = bool(dbg.get('loaded'))
checks['曲线数 > 0'] = (dbg.get('curveN') or 0) > 0

# 多点采样：用 dbg 里记录的模型，抓一组变化中的参数
PIDS = sys.argv[2].split(',') if len(sys.argv) > 2 else ['Param108', 'Param113']
V = ("(()=>{try{const m=window.__l2ModelRef();const c=m.internalModel.coreModel;const out={};"
     "for(const nm of %s){const i=c.getParameterIndex(nm);"
     "if(i>=0) out[nm]=+c.getParameterValueByIndex(i).toFixed(4);}return JSON.stringify(out)}"
     "catch(e){return '{}'}})()") % json.dumps(PIDS)

samples = []
for _ in range(4):
    samples.append(json.loads(pg.ev(V) or '{}'))
    time.sleep(0.7)
print('采样:', [json.dumps(s) for s in samples])

changed = any(
    any(abs(samples[i].get(k, 0) - samples[j].get(k, 0)) > 1e-3 for k in PIDS)
    for i in range(len(samples)) for j in range(i + 1, len(samples))
)
checks['参数随时间变化（阳性）'] = changed

# 阴性对照：关掉开关后应停止变化
pg.ev("window.__l2AmbientOn=false")
time.sleep(0.5)
off_samples = []
for _ in range(3):
    off_samples.append(json.loads(pg.ev(V) or '{}'))
    time.sleep(0.7)
still_changing = any(
    any(abs(off_samples[i].get(k, 0) - off_samples[j].get(k, 0)) > 1e-3 for k in PIDS)
    for i in range(len(off_samples)) for j in range(i + 1, len(off_samples))
)
checks['关闭开关后停止变化（阴性对照）'] = (not still_changing)
pg.ev("window.__l2AmbientOn=true")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
