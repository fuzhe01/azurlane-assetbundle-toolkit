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
diff <model> --fire <动作名>          同页内：采基线 → play(动作) → 再采样（推荐，因果明确）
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
  return JSON.stringify({group:g, vals:o, miss:miss.slice(0,20), missN:miss.length, paramCount:(function(){try{return core.getParameterCount()}catch(e){return null}})()});
})()"""


def _kill_stale():
    try:
        import subprocess
        cmd = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
               "Where-Object { $_.CommandLine -match 'chrome_(pdiff|tleak|param)' } | "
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

    # ③ relation —— 🔴 2026-12-13 修正（audit-paramdiff）：必须**按该模型的行 id 精确取**，
    #    不能全局扫描 ship_l2d.json 的 3900 行（那会把全库 64 个名字无差别灌进来，
    #    实测 aerbien_3 自身 relation 为空集却被标了 3 条 relation type103）。
    src = _load(os.path.join(R, 'inputs', 'azdata', 'ship_l2d.json'))
    rows = src if isinstance(src, list) else list(src.values())
    # 该模型有哪些行 id（来自产物 ship_l2d_map）
    row_ids = set()
    for row in (lm.get(model) or []):
        if isinstance(row, dict) and row.get('id') is not None:
            row_ids.add(str(row.get('id')))
    by_id = {str(r.get('id')): r for r in rows if isinstance(r, dict) and r.get('id') is not None}
    for rid in row_ids:
        row = by_id.get(rid)
        if not row:
            continue
        rel = row.get('relation_parameter')
        if not rel:
            continue
        for it in (rel.get('list') or []):
            pn = it.get('name')
            if pn:
                w.setdefault(pn, []).append('relation type%s(行%s)' % (it.get('type'), rid))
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
        tot = d.get('paramCount')
        print('  待机组=%s  候选 %d 个 / core 总数 %s  取到 %d  缺失 %d'
              % (d.get('group'), len(names), tot if tot else '?',
                 len(d.get('vals') or {}), d.get('missN', 0)))
        return 0
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


def cmd_diff(model, base_path, thresh=0.01, max_print=30):
    fire_mode = '--fire' in sys.argv
    base = _load(base_path) if base_path and os.path.isfile(str(base_path)) else {}
    if not base and not fire_mode:
        print('基线读不到:', base_path)
        return 1
    if not base:
        base = {'vals': {}, 'group': '(无文件基线，将用同页基线)'}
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
        if not names:
            # --fire 模式没有文件基线时，用模型已知参数名当候选（否则 names 为空 ⇒ 取到 0 个）
            names = _param_names(model)
            print('  [--fire] 无文件基线，用模型已知参数名: %d 个' % len(names))

        # 🔴 2026-12-13 新增 --fire（audit-paramdiff 的核心建议）：
        #    没有它时 diff 比较的是「两个会话的同一时刻」⇒ 差分全来自 idle 相位漂移，
        #    写入者标签只能解释静态归属、不能解释「本次差异是谁造成的」。
        #    有它时在**同一页面内**：采基线 → 执行注入 → 再采样 ⇒ 差分的因果锚点明确。
        fire = None
        if '--fire' in sys.argv:
            i = sys.argv.index('--fire')
            if i + 1 < len(sys.argv):
                fire = sys.argv[i + 1]
        if fire:
            inpage_base = pg.ev(SNAP_BY_NAME.replace('__NAMES__', json.dumps(names)))
            b = json.loads(inpage_base) if isinstance(inpage_base, str) else inpage_base
            print('  [--fire] 同页基线：待机组=%s 取到 %d 个'
                  % (b.get('group'), len(b.get('vals') or {})))
            print('  [--fire] 执行: __l2play(%r)' % fire)
            pg.ev("(function(){try{window.__l2play(%s);}catch(e){}return 1})()" % json.dumps(fire))
            time.sleep(2.5)
            base = b      # 用同页基线覆盖文件基线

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
            tags = w.get(pn) or []
            idle_t = [t for t in tags if t.startswith('idle稳态')]
            who_t = [t for t in tags if not t.startswith('idle稳态')]
            idle_s = idle_t[0] if idle_t else '无'
            who = ' / '.join(who_t) or '（无机器/relation——物理或引擎层）'
            print('  %-22s now=%-10s base=%-10s Δ=%-9s | %s | 写入者=%s'
                  % (pn, v, b, round(v - b, 4), idle_s, who))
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
        # 🔴 2026-12-13 修（实测踩到）：位置参数必须跳过 --xxx 与其值，
        #    否则 `diff m --fire main_2` 会把 '--fire' 当成基线路径。
        FLAGS_WITH_VALUE = {'--thresh', '--max-print', '--fire', '--base'}
        pos = []
        i = 1
        while i < len(argv):
            a = argv[i]
            if a in FLAGS_WITH_VALUE:
                i += 2
                continue
            if a.startswith('--'):
                i += 1
                continue
            pos.append(a)
            i += 1
        model = pos[0] if pos else 'aerbien_3'
        base = pos[1] if len(pos) > 1 else os.path.join(R, '.diag', 'param_base_%s.json' % model)
        if '--base' in argv:
            base = argv[argv.index('--base') + 1]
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
