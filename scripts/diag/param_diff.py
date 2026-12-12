#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""param_diff.py — 参数态差分 + 写入者归属（移植 SIREN `scripts/tests/probe/diff.mjs`）

## 为什么需要（V17-b P1-a）
排查「复位不干净 / 参数被谁写坏了」这类问题时，只知道「某参数变了」没用，
必须知道**是谁写的**。SIREN 的 `diff.mjs` 用四类归属回答这个问题：
```
① idle 常量曲线末值    → 待机组把参数钉在某个值
② 机器的 parameterName → 该 drag 行在驱动它
③ relation             → 参数联动
④ 都不是               → 物理或引擎层（Cubism 物理、曲线叠加…）
```
我们此前没有这个能力，只能靠逐个探针手工比对。

## 本工具的两个子命令
```
snapshot <model>                    读当前页面 core 的全部参数值，落一份基线 JSON
diff <model> --base <基线.json>      与基线差分，逐参标注写入者归属
```

## 归属数据源（都是本项目已有的）
```
· idle 稳态值：Output/gallery_v2/motion_chain.json → models[model].switch_params
· 机器 param ：Output/gallery_v2/ship_l2d_map.json → models[model][*].param
· relation   ：权威源 inputs/azdata/ship_l2d.json 的 relation_parameter.list（产物里没导出）
```

## 判据读载荷
读 `core.getParameterValueByIndex` 的**真值**，不读任何状态标签。
"""
import json
import os
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

CUT = ("(function(){var tb=[].slice.call(document.querySelectorAll('#mTabs .tab'))"
       ".filter(function(x){return x.dataset&&x.dataset.k==='live2d'&&!x.classList.contains('dis');})[0];"
       "if(!tb)return 'NO_TAB';if(tb.classList.contains('on'))return 'A';tb.click();return 'OK';})()")

# 读全部参数（id + value），走 core 真值
SNAP = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return '{}';
  var core=m.internalModel.coreModel;
  var n=core.getParameterCount(), o={}, g=String((m.internalModel.motionManager.state||{}).currentGroup||'');
  for(var i=0;i<n;i++){
    var id=null; try{ id=core.getParameterId?core.getParameterId(i):null; }catch(e){}
    if(id===null){
      /* 该 core 没有 getParameterId（实测），用已知参数名反查 */
      continue;
    }
    var v=null; try{ v=core.getParameterValueByIndex(i); }catch(e){}
    if(v!=null) o[String(id)]=+v.toFixed(6);
  }
  return JSON.stringify({group:g, count:n, vals:o});
})()"""

# 参数名 → 值（用 ship_para_range / switch_params 里的名字反查，比枚举可靠）
SNAP_BY_NAME = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return '{}';
  var core=m.internalModel.coreModel;
  var names=__NAMES__;
  var o={}, miss=[];
  for(var k=0;k<names.length;k++){
    var pn=names[k], idx=-1, v=null;
    try{ idx=core.getParameterIndex(pn); }catch(e){}
    if(idx>=0){ try{ v=core.getParameterValueByIndex(idx); }catch(e){} }
    if(idx>=0 && v!=null) o[pn]=+v.toFixed(6); else miss.push(pn);
  }
  var g=String((m.internalModel.motionManager.state||{}).currentGroup||'');
  return JSON.stringify({group:g, vals:o, miss:miss.slice(0,20), missN:miss.length});
})()"""


def _kill_stale():
    try:
        import subprocess
        cmd = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
               "Where-Object { $_.CommandLine -match 'azdiag' } | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
        return subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                              capture_output=True, text=True, timeout=30).returncode
    except Exception:
        return -1


def _load(p):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return {}


def _writers(model):
    """构建 参数名 → 写入者描述 的映射。"""
    w = {}

    # ① idle 稳态（motion_chain.switch_params）
    mc = _load(os.path.join(R, 'Output', 'gallery_v2', 'motion_chain.json'))
    mm = (mc.get('models') or {}).get(model) or {}
    for pn, val in (mm.get('switch_params') or {}).items():
        w.setdefault(pn, []).append('idle稳态=%s' % val)

    # ② 机器 param（ship_l2d_map 的行 param）
    lm = _load(os.path.join(R, 'Output', 'gallery_v2', 'ship_l2d_map.json'))
    for row in (lm.get(model) or []):
        if not isinstance(row, dict):
            continue
        pn = row.get('param')
        if pn and pn != 'empty':
            w.setdefault(pn, []).append('机器[%s] param' % (row.get('draw') or '?'))

    # ③ relation（权威源 relation_parameter.list[].name）
    src = _load(os.path.join(R, 'inputs', 'azdata', 'ship_l2d.json'))
    rows = src if isinstance(src, list) else list(src.values())
    # 该模型对应的 ship_skin_id 集合
    skins = set()
    for row in (lm.get(model) or []):
        if isinstance(row, dict) and row.get('id'):
            pass
    for row in rows:
        if not isinstance(row, dict):
            continue
        rel = row.get('relation_parameter')
        if not rel:
            continue
        for it in (rel.get('list') or []):
            pn = it.get('name')
            if pn:
                w.setdefault(pn, []).append('relation type%s' % it.get('type'))
    return w


def _param_names(model):
    """收集该模型所有已知参数名（用于按名取值）。"""
    names = set()
    lm = _load(os.path.join(R, 'Output', 'gallery_v2', 'ship_l2d_map.json'))
    for row in (lm.get(model) or []):
        if isinstance(row, dict):
            if row.get('param') and row['param'] != 'empty':
                names.add(row['param'])
            for k in ('react_pos_x', 'react_pos_y'):
                pass
    mc = _load(os.path.join(R, 'Output', 'gallery_v2', 'motion_chain.json'))
    mm = (mc.get('models') or {}).get(model) or {}
    names.update((mm.get('switch_params') or {}).keys())
    for grp in (mm.get('state_params') or {}).values() if isinstance(mm.get('state_params'), dict) else []:
        if isinstance(grp, dict):
            names.update(grp.keys())
    pr = _load(os.path.join(R, 'Output', 'gallery_v2', 'ship_para_range.json'))
    names.update((pr.get(model) or {}).keys())
    return sorted(n for n in names if n)


def cmd_snapshot(model, out_path):
    _kill_stale()
    time.sleep(3)
    import cdp_helper
    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % model,
        win=(1400, 900), tag='pdiff')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(13)
        names = _param_names(model)
        print('参数名候选:', len(names))
        raw = pg.ev(SNAP_BY_NAME.replace('__NAMES__', json.dumps(names)))
        d = json.loads(raw) if isinstance(raw, str) else raw
        d['model'] = model
        d['t'] = time.time()
        with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print('已落基线: %s' % out_path)
        print('  待机组=%s  取到 %d 个参数  缺失 %d 个'
              % (d.get('group'), len(d.get('vals') or {}), d.get('missN', 0)))
        return 0
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


def cmd_diff(model, base_path, thresh=0.01, max_print=30):
    base = _load(base_path)
    if not base:
        print('基线读不到:', base_path)
        return 1
    _kill_stale()
    time.sleep(3)
    import cdp_helper
    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % model,
        win=(1400, 900), tag='pdiff')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(13)
        names = sorted((base.get('vals') or {}).keys())
        raw = pg.ev(SNAP_BY_NAME.replace('__NAMES__', json.dumps(names)))
        cur = json.loads(raw) if isinstance(raw, str) else raw
        bv = base.get('vals') or {}
        cv = cur.get('vals') or {}
        w = _writers(model)

        diffs = []
        for pn, b in bv.items():
            v = cv.get(pn)
            if v is None:
                continue
            if abs(v - b) > thresh:
                diffs.append((pn, v, b))
        diffs.sort(key=lambda x: -abs(x[1] - x[2]))

        print('=== 与基线差分 %d 个（阈值 %s）===' % (len(diffs), thresh))
        print('  基线待机组=%s  当前待机组=%s' % (base.get('group'), cur.get('group')))
        for pn, v, b in diffs[:max_print]:
            who = ' / '.join(w.get(pn) or []) or '（无机器/曲线——物理或引擎层）'
            print('  %-22s now=%-10s base=%-10s  Δ=%-9s | 写入者=%s'
                  % (pn, v, b, round(v - b, 4), who))
        if len(diffs) > max_print:
            print('  ...（还有 %d 个，用 --max-print 调大）' % (len(diffs) - max_print))
        return 0
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


def main():
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        return 0
    sub = argv[0]
    if sub == 'snapshot':
        model = argv[1] if len(argv) > 1 else 'aerbien_3'
        out = argv[2] if len(argv) > 2 else os.path.join(R, '.diag', 'param_base_%s.json' % model)
        return cmd_snapshot(model, out)
    if sub == 'diff':
        model = argv[1] if len(argv) > 1 else 'aerbien_3'
        base = argv[2] if len(argv) > 2 else os.path.join(R, '.diag', 'param_base_%s.json' % model)
        th = 0.01
        if '--thresh' in argv:
            th = float(argv[argv.index('--thresh') + 1])
        mp = 30
        if '--max-print' in argv:
            mp = int(argv[argv.index('--max-print') + 1])
        return cmd_diff(model, base, th, mp)
    print('未知子命令:', sub)
    return 1


if __name__ == '__main__':
    sys.exit(main())
