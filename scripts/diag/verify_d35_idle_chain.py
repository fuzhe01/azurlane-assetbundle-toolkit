#!/usr/bin/env python3
"""D35 idle_enable / idle_ignore / idle_focus 判据（不启浏览器）。

## 两层判据

**层 1 数据链**（纯 Python 读文件）
  ① 真源有：`inputs/azdata/ship_l2d.json` 的 `active_trigger_active.{idle_enable,idle_ignore,idle_focus}`
  ② 产物有：`Output/gallery_v2/ship_l2d_map.json` 同名行带同值字段
  ③ 结构对：必须是 `[[待机号, 列表], ...]`
  ④ 数量对：行数与真源一致（208 / 1 / 1）
  ⑤ 阴性：多数行不含该字段（不是"全都写"）

**层 2 选行载荷**（node 真跑 `gallery_src/l2d_trigger.js` 的 createGate）
  ⑥ 阳性：真数据 `guanghui_7/touch_drag8` 在 idle=8 时选出 9 项白名单 + 1 项黑名单
  ⑦ 阴性：同一行在 idle=5 时**未命中** ⇒ enable/ignore 都必须为 null（真源"什么都不设"）
  ⑧ 两侧独立（audit-d35-chain P1）：只给 idle_enable 的行，ignore 侧必须走兜底；
     只给 idle_ignore 的行，enable 侧必须走兜底
  ⑨ 空表 = 不拦（真源 `#enableActions > 0`）：idle=0 命中空表 ⇒ enable.size==0 且
     `_gateBlocked('任意动作')` 必须返回 false

⚠️ 层 2 才是能证伪门控实现的判据。层 1 只证明导出器写对了文件
（审核员指出：把 l2d_trigger.js 整段删掉，层 1 照样 PASS）。

退出码 = 结论。0 = PASS。
"""
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TRUE_SRC = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
ARTIFACT = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
TRIGGER = os.path.join(ROOT, 'gallery_src', 'l2d_trigger.js')


# ───────────────────────── 层 1：数据链 ─────────────────────────

def load_rows(p):
    d = json.load(io.open(p, encoding='utf-8'))
    return d if isinstance(d, list) else list(d.values())


def count_true_src():
    rows = load_rows(TRUE_SRC)
    n = {'idle_enable': 0, 'idle_ignore': 0, 'idle_focus': 0}
    for r in rows:
        if not isinstance(r, dict):
            continue
        ata = r.get('action_trigger_active')
        if not isinstance(ata, dict) or not ata:
            continue
        if isinstance(ata.get('idle_enable'), list) and ata['idle_enable']:
            n['idle_enable'] += 1
        if isinstance(ata.get('idle_ignore'), list) and ata['idle_ignore']:
            n['idle_ignore'] += 1
        if ata.get('idle_focus') == 1:
            n['idle_focus'] += 1
    return n


def count_artifact():
    d = json.load(io.open(ARTIFACT, encoding='utf-8'))
    n = {'idle_enable': 0, 'idle_ignore': 0, 'idle_focus': 0}
    bad_struct = []
    total_rows = 0
    for sk, rows in d.items():
        for r in rows:
            total_rows += 1
            for k in ('idle_enable', 'idle_ignore'):
                v = r.get(k)
                if v is None:
                    continue
                n[k] += 1
                if not (isinstance(v, list) and all(
                        isinstance(p, list) and len(p) >= 2 for p in v)):
                    bad_struct.append((sk, r.get('draw'), k, v))
            if r.get('idle_focus') == 1:
                n['idle_focus'] += 1
    return n, bad_struct, total_rows


# ───────────────────────── 层 2：选行载荷（node 跑真模块） ─────────────────────────

NODE_HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
const g = {}; g.window = g; g.globalThis = g;
g.performance = { now: () => 0 };
vm.createContext(g);
vm.runInContext(src, g);

function mkGate(rows, idle) {
  return g.L2DTrigger.createGate({
    getSkinKey: () => 'k', getRows: () => rows, getCore12: () => null,
    getGateEnable: () => null, getGateIgnore: () => null, getIdleIdx: () => idle,
  });
}
function sets(gate, act) {
  const r = gate._gateSets(act);
  return { enable: r.enable ? [...r.enable] : null,
           ignore: r.ignore ? [...r.ignore] : null };
}

const out = {};

// ⑥⑦ 真数据：guanghui_7 / touch_drag8
try {
  const d = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const row = (d['guanghui_7'] || []).find(r => r.draw === 'TouchDrag8');
  if (!row) { out.err = 'guanghui_7/TouchDrag8 不在产物里'; }
  else {
    const act = row.action || 'touch_drag8';
    out.real_idle8 = sets(mkGate([row], 8), act);
    out.real_idle5 = sets(mkGate([row], 5), act);
    out.real_idle0 = sets(mkGate([row], 0), act);
    // ⑨ 空表 = 不拦
    const g0 = mkGate([row], 0);
    g0._gateSets(act);
    out.real_idle0_blocked = g0._gateBlocked('任意动作');
  }
} catch (e) { out.err = String(e && e.message || e); }

// ⑩ type=12 不得全局并入 ig（audit-d35-round2 新发现 #3）
// ⚠️ 2026-12-11 更正：真实数据里 at.type==12 的 23 行 action/draw **全为空**，
//    _gateSets 按动作名匹配时全部 continue 跳过 ⇒ 旧代码从未执行，删的是**死代码**。
//    本组用例是用**合成行**（同时带 action 和 at.type=12）证明「若出现这种行，旧实现会错」
//    ⇒ 属**防御性判据**，不能当作「线上有 bug」的证据。
try {
  const rows12 = [
    { action: 'A', ignore: ['i1'], idle_ignore: [[3, ['z']]] },
    { at: { type: 12, num: [0,1], parameter: 'P12' }, ignore: ['UI_X','UI_Y'] },
  ];
  // idle=5 未命中 idle_ignore 表 ⇒ ignore 必须是 null（不能被 type=12 拼出来）
  out.t12_unhit = sets(mkGate(rows12, 5), 'A');
  // 区间内 ⇒ 该拦；区间外 ⇒ 不该拦
  const mkCore = (v) => ({ getParameterIndex: (n) => (n === 'P12' ? 0 : -1),
                           getParameterValueByIndex: () => v });
  const rowsOnly12 = [{ at: { type: 12, num: [0,1], parameter: 'P12' }, ignore: ['UI_X'] }];
  const gIn = g.L2DTrigger.createGate({ getSkinKey: () => 'k', getRows: () => rowsOnly12,
    getCore12: () => mkCore(0.5), getGateEnable: () => null, getGateIgnore: () => null,
    getIdleIdx: () => 5 });
  out.t12_in = gIn._gateBlocked('UI_X');
  const gOut = g.L2DTrigger.createGate({ getSkinKey: () => 'k', getRows: () => rowsOnly12,
    getCore12: () => mkCore(5), getGateEnable: () => null, getGateIgnore: () => null,
    getIdleIdx: () => 5 });
  out.t12_out = gOut._gateBlocked('UI_X');
} catch (e) { out.err3 = String(e && e.message || e); }

// ⑧ 两侧独立
try {
  const onlyE = [{ action: 'A', enable: ['e1','e2'], ignore: ['i1','i2'],
                   idle_enable: [[8, ['x']]] }];
  out.onlyE = sets(mkGate(onlyE, 8), 'A');
  const onlyI = [{ action: 'A', enable: ['e1','e2'], ignore: ['i1','i2'],
                   idle_ignore: [[8, ['y']]] }];
  out.onlyI = sets(mkGate(onlyI, 8), 'A');
} catch (e) { out.err2 = String(e && e.message || e); }

process.stdout.write(JSON.stringify(out));
"""


def run_node_harness():
    if not os.path.exists(TRIGGER):
        return None, 'l2d_trigger.js 不存在'
    r = subprocess.run(
        ['node', '-e', NODE_HARNESS, '--', TRIGGER, ARTIFACT],
        capture_output=True, text=True, encoding='utf-8', timeout=90)
    if r.returncode != 0:
        return None, (r.stderr or '')[:400]
    try:
        return json.loads(r.stdout), None
    except Exception as e:
        return None, 'JSON parse: %s / %s' % (e, (r.stdout or '')[:200])


def main():
    print('=== D35 idle_* 判据（层1 数据链 + 层2 选行载荷）===')
    for p in (TRUE_SRC, ARTIFACT):
        if not os.path.exists(p):
            print('[FAIL] 缺文件', p)
            return 1

    ts = count_true_src()
    art, bad_struct, total = count_artifact()
    print('真源 :', ts)
    print('产物 :', art, '（总行 %d）' % total)
    print()

    checks = []
    for k in ('idle_enable', 'idle_ignore', 'idle_focus'):
        checks.append(('L1 %s 行数一致且非空 (%d)' % (k, ts[k]),
                       (ts[k] == art[k]) and ts[k] > 0))
    checks.append(('L1 结构 = [[待机号, 列表],...]', len(bad_struct) == 0))
    if bad_struct:
        for b in bad_struct[:5]:
            print('  结构异常:', b)
    checks.append(('L1 阴性：多数行不含 idle_enable（不是"全都写"）',
                   art['idle_enable'] < total // 100))

    # ── 层 2 ──
    res, err = run_node_harness()
    if err:
        print('  ⚠️ 层2 无法执行:', err)
        checks.append(('L2 选行载荷可执行（node 跑真模块）', False))
    else:
        r8 = res.get('real_idle8') or {}
        r5 = res.get('real_idle5') or {}
        r0 = res.get('real_idle0') or {}
        print('  真数据 guanghui_7/touch_drag8:')
        print('    idle=8 →', json.dumps(r8, ensure_ascii=False)[:200])
        print('    idle=5 →', json.dumps(r5, ensure_ascii=False)[:120])
        print('    idle=0 →', json.dumps(r0, ensure_ascii=False)[:120])
        print('    idle=0 _gateBlocked →', res.get('real_idle0_blocked'))
        print('  两侧独立:')
        print('    only idle_enable →', json.dumps(res.get('onlyE'), ensure_ascii=False))
        print('    only idle_ignore →', json.dumps(res.get('onlyI'), ensure_ascii=False))

        checks.append(('L2⑥ 阳性：idle=8 选出 9 白 + 1 黑',
                       (len(r8.get('enable') or []) == 9
                        and (r8.get('ignore') or []) == ['touch_idle1'])))
        checks.append(('L2⑦ 阴性：idle=5 未命中 ⇒ enable/ignore 均 null',
                       (r5.get('enable') is None and r5.get('ignore') is None)))
        oe = res.get('onlyE') or {}
        oi = res.get('onlyI') or {}
        checks.append(('L2⑧a 只给 idle_enable ⇒ ignore 走兜底 [i1,i2]',
                       (oe.get('enable') == ['x']
                        and (oe.get('ignore') or []) == ['i1', 'i2'])))
        checks.append(('L2⑧b 只给 idle_ignore ⇒ enable 走兜底 [e1,e2]',
                       ((oi.get('enable') or []) == ['e1', 'e2']
                        and oi.get('ignore') == ['y'])))
        checks.append(('L2⑨ 命中空表 ⇒ 不拦（size==0 且 _gateBlocked=false）',
                       ((r0.get('enable') == [] or r0.get('enable') is None)
                        and res.get('real_idle0_blocked') is False)))
        # ⑩ type=12 三条（audit-d35-round2 新发现 #3）
        t12u = res.get('t12_unhit') or {}
        print('  type=12:')
        print('    未命中+有12行 →', json.dumps(t12u, ensure_ascii=False))
        print('    区间内 blocked =', res.get('t12_in'), '| 区间外 blocked =', res.get('t12_out'))
        checks.append(('L2⑩a [防御] 若 type=12 行带 action，其 ignore 不得全局并入',
                       (t12u.get('ignore') is None and t12u.get('enable') is None)))
        checks.append(('L2⑩b type=12 区间内仍应拦（没把功能一起删掉）',
                       res.get('t12_in') is True))
        checks.append(('L2⑩c type=12 区间外不拦（区间不满足≠拦）',
                       res.get('t12_out') is False))

    print()
    print('── 判据 ──')
    for name, ok in checks:
        print('  %s %s' % ('✅' if ok else '❌', name))
    failed = [n for n, ok in checks if not ok]
    print()
    if failed:
        print('VERDICT: FAIL — %d/%d：%s' % (len(failed), len(checks), ', '.join(failed)))
        return 1
    print('VERDICT: PASS — %d/%d' % (len(checks), len(checks)))
    return 0


if __name__ == '__main__':
    sys.exit(main())