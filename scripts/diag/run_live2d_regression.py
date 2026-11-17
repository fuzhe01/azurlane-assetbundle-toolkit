#!/usr/bin/env python3
"""Live2D 全层回归（L1–L5）—— 一条命令跑完六层判据。

## 为什么需要它
本轮反复出现「改了 A 坏了 B」，根因是没有一条**可重复、可一键**的全量回归。
每次都是零散跑几个脚本，看不全。

## 覆盖
```
L1 构图       verify_l1_conformance.py    238 模型 × 渲染高/中心/偏差
L2 参数写入   verify_l2_params.py         重申集合划分 + 0.4 收敛门 + 三字段
L2 不重申     verify_l2_no_repeat.py      171 行不被每帧写（视线/物理驱动）（4 条）
L3 拖动吸附   verify_l3_snap.py           未过中点回原档 / 过中点进下一档
L4 点击判定   verify_l4_click.py          30px/0.5s/单次位移（6 条）
L4 type=12    verify_l4_extend.py         EXTEND_ACTION_RULE 黑名单并入门控（4 条）
L4 开场动作  verify_l4_opening.py        change_in > login 优先级（3 条）
L5 联动       verify_l5_relation.py       101/102/103/104 四类
L5 listener    verify_l5_listener.py       listener_data 四通道（4 条）
L6 遮罩       —— blocked（无游戏基准，不跑）
附加          verify_param_handoff.py     保持性 H1/H2/H3
              verify_split_follow.py      分屏线可反复拖
```

## 用法
```
py -3 scripts/diag/run_live2d_regression.py            # 全跑（约 40~60 分钟）
py -3 scripts/diag/run_live2d_regression.py --quick    # 只跑快层（L2~L5 + 附件，跳过 L1 全量）
py -3 scripts/diag/run_live2d_regression.py --only L3,L4
py -3 scripts/diag/run_live2d_regression.py --l1-limit 40   # L1 只跑前 40 个
```

## 退出码
```
0  全部通过
1  有失败
2  有失败且其中包含「真缺陷」（非 N/A）
```

## 每层的判定口径
取子脚本**自己的**退出码，不重新解释它的输出 ——
「不替被测对象说话」是本轮反复强调的纪律。
"""
import io
import json
import os
import subprocess
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
DIAG = os.path.join(ROOT, 'scripts', 'diag')
sys.stdout.reconfigure(encoding='utf-8')

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')

# (层名, 脚本, 附加环境变量, 是否属于 --quick 跳过)
# ===== fast tier (2026-11-16) =====
# --fast runs ONLY this subset: one representative per mechanism layer (L1~L5)
# plus every zero-cost static audit (they take <2s each and catch doc/code drift).
# Rationale: full suite = 49 layers / ~26 min; most of it is browser startup.
# --fast targets ~8 min while still touching all six layers.
# Full run stays the release gate.
FAST_CORE = {
    'L1 LimitYPos',        # L1 geometry (cjk offset list)
    'L1 offsetScale',      # L1 live2d_offset[4] chain
    'L2 逐步依赖',        # L2 11-step order: A writes, B overrides
    'L2 参数写入',          # L2 param write
    'L2 不重申',            # L2 repeat-flag semantics
    'L2 三字段',            # L2 three-field independence
    'L3 吸附纯函数',        # L3 snap (pure fn, no geometry)
    'L4 点击判定',          # L4 click 30px/0.5s
    'L4 type1双门',         # L4 type=1 double gate
    'L4 type10进度',        # L4 type=10 progress
    'L5 listener三型',      # L5 listener 3 channels
    'L5 map推进',           # L5 relation.map stepping
    '附加 消融对照',         # ablation: prove criteria are not always-green
    '附加 判据审计',         # judge claims (ghost declarations)
    '附加 数字核验',         # spec numbers
    '附加 文档一致',         # doc vs actual
    '附加 truthy扫描',       # pipeline truthy traps
}

LAYERS = [
    ('L1 构图',      'verify_l1_conformance.py', {},                       False),
    ('L1 LimitYPos','verify_l1_limitypos.py', {},                       True),
    ('L1 N1阴性',  'verify_l1_n1.py',          {},                       True),
    ('L1 三条判据','verify_l1_three_criteria.py',{'SHIP':'feiteliekaer_4'},  True),
    ('L1 offsetScale','verify_l1_offset_scale.py',{},                       True),
    ('L1 构图公式','audit_l1_formula.py',     {},                       True),
    ('L1 尺度口径','audit_scale_index.py',    {},                       True),
    ('L1 C1-2抽样','sample_l1_c12.py',        {'SAMPLE_N':'19'},         True),
    ('L2 参数写入',  'verify_l2_params.py',      {},                       True),
    ('L2 不重申',    'verify_l2_no_repeat.py',   {},                       True),
    ('L2 flag分支表','audit_l2_flag_branches.py', {},                       True),
    ('L4 16分支覆盖','audit_l4_trigger16.py',  {},                       True),
    ('L5 relation四类','audit_l5_relation_types.py',{},                    True),
    ('L5 map离线审计','audit_l5_map.py',        {},                       True),
    ('L2 写入名单','verify_l2_write_list.py',   {'SHIP':'shi_2'},          True),
    ('L2 step11顺序','verify_l2_step11.py',     {},                       True),
    ('L2 逐步依赖','verify_l2_step_order.py', {'SHIP': 'jianwu_2'},       True),
    ('L2 三字段','verify_l2_three_fields.py',{'SHIP':'feiteliekaer_4'},  True),
    ('L2 收敛门0.05','verify_l2_converge05.py', {'SHIP': 'ankeleiqi_4'},      True),
    ('L2 None行','verify_l2_none_rows.py',   {},                       True),
    ('L2 物理',      'verify_l2_physics.py',     {},                       True),
    ('L2 gyro',     'verify_l2_gyro.py',        {},                       True),
    ('L3 拖动吸附',  'verify_l3_snap.py',        {'SHIP': 'feiteliekaer_4',
                                                  'DRAW': 'TouchDrag28',
                                                  'PARAM': 'touch_drag28',
                                                  'GROUP': 'idle17'},      True),
    ('L3 吸附纯函数','verify_l3_snap_pure.py',  {'SHIP': 'aerbien_3'},    True),
    ('L4 点击判定',  'verify_l4_click.py',       {'SHIP': 'feiteliekaer_4'}, True),
    ('L4 type2抽样','sample_l4_click_models.py',{'MODELS_N':'5'},        True),
    ('L4 type12',    'verify_l4_extend.py',     {},                       True),
    ('L4 开场动作',  'verify_l4_opening.py',    {},                       True),
    ('L4 触摸部位',  'verify_l4_touchpart.py',   {},                       True),
    ('L4 触发门控',  'verify_l4_gate.py',        {},                       True),
    ('L4 type3按住', 'verify_l4_type3.py',       {},                       True),
    ('L4 type1双门', 'verify_l4_type1.py',       {},                       True),
    ('L4 type1边界','verify_l4_type1_bound.py', {},                       True),
    ('L4 type10进度','verify_l4_type10.py',       {},                       True),
    ('L4 type9/11','verify_l4_type9_11.py',   {},                       True),
    ('L4 type13/5','verify_l4_type13_5.py',   {},                       True),
    ('L5 联动',      'verify_l5_relation.py',    {},                       True),
    ('L5 listener',  'verify_l5_listener.py',  {},                       True),
    ('L5 listener通道','verify_l5_listener_ch.py',{'SHIP': 'aersasi_3'},     True),
    ('L5 listener三型','verify_l5_listener_all.py',{},                       True),
    ('L5 联动活体','verify_l5_rel_live.py',  {'SHIP': 'baifeng_2'},      True),
    ('L5 map推进','verify_l5_rel_map.py',   {'SHIP': 'ankeleiqi_4', 'PID': 'touch_drag9'}, True),
    ('附加 保持性',  'verify_param_handoff.py',  {},                       True),
    ('附加 分屏线',  'verify_split_follow.py',   {},                       True),
    ('附加 消融对照','verify_ablation.py',       {},                       True),
    ('附加 判据审计','audit_judge_claims.py',   {},                       True),
    ('附加 数字核验','audit_spec_numbers.py',   {},                       True),
    ('附加 门控对齐','audit_gate_operators.py', {},                       True),
    ('附加 引用核验','audit_doc_paths.py',     {},                       True),
    ('附加 可见体检','verify_visual_smoke.py',  {'PRESET_RISK':'1','LIMIT':'6'},            True),
    ('附加 可见异常','verify_visual_anomaly.py', {},                       True),
    ('附加 黑区形状','verify_dark_shape.py',   {},                       True),
    ('附加 GAPS审计','audit_gaps_open.py',      {},                       True),
    ('附加 交付审计','audit_delivery.py',       {},                       True),
    ('附加 truthy扫描','audit_pipeline_truthy.py',{},                    True),
    ('附加 文档一致','audit_doc_vs_actual.py', {},                       True),
    ('附加 判据语义','audit_na_semantics.py', {},                       True),
    ('附加 字段消费','audit_field_consumption.py', {},                True),
    ('附加 互动对账','l2d_interaction_scan.py', {'BASELINE':'17'},          True),
    ('附加 渲染静态','scan_render_anomaly.py',   {'BASELINE':'15'},         True),
    ('G-33 revert_idx','verify_g33_revert_idx.py', {},                     True),
    ('附加 时序健康','audit_timing_health.py',{},                       True),
    ('附加 区分力','audit_discrimination.py', {},                       True),
    ('附加 目标映射','audit_goal_mapping.py', {},                       True),
    ('附加 分层抽样','layered_sample.py',      {},                       False),
    ('附加 L6就绪','audit_l6_readiness.py',  {},                       True),
    ('附加 全量就绪','audit_full_run_readiness.py',{},              True),
]


def run_one(name, script, extra_env, l1_limit, timeout_s=3600):
    path = os.path.join(DIAG, script)
    if not os.path.isfile(path):
        return {'name': name, 'script': script, 'status': 'MISSING',
                'rc': None, 'tail': '脚本不存在'}
    env = dict(os.environ)
    env['GALLERY_BASE'] = BASE
    env['PYTHONPATH'] = os.pathsep.join(
        [os.path.join(ROOT, 'scripts'), DIAG, env.get('PYTHONPATH', '')])
    env['AL_NO_PURGE'] = '1'
    env.update(extra_env)
    if l1_limit and script.startswith('verify_l1'):
        env['LIMIT'] = str(l1_limit)

    # ★ 2026-11-16：**环境抖动 vs 产品缺陷必须能区分**。
    #   实测（同一轮）：L5 联动 跑满 388s 后抛
    #     websocket ConnectionResetError（CDP 传输层断）
    #   单独重跑同一层 ⇒ 19/19 通过 ⇒ 那是**传输层抖动，不是产品缺陷**。
    #   旧实现把它记成 FAIL，与「判据真红了」混为一谈。
    #   ⇒ 这里对**传输层异常**自动重试一次，并在结果里显式标 `retried`：
    #     重试后通过 ⇒ status=PASS + env_retry=True（保留痕迹，不静默）
    #     重试后仍失败 ⇒ 照常 FAIL（真缺陷不会被重试掩盖）
    ENV_ERR = ('ConnectionResetError', 'ConnectionAbortedError',
               'ConnectionRefusedError', 'BrokenPipeError',
               'WebSocketConnectionClosedException', 'TimeoutError')
    def _attempt():
        t = time.time()
        try:
            rr = subprocess.run([sys.executable, path], cwd=ROOT, env=env,
                                capture_output=True, text=True, timeout=timeout_s,
                                encoding='utf-8', errors='replace')
            o = (rr.stdout or '') + (rr.stderr or '')
            c = rr.returncode
        except subprocess.TimeoutExpired as e:
            o = ((e.stdout or '') if isinstance(e.stdout, str) else '') + '\n[TIMEOUT]'
            c = 'TIMEOUT'
        return c, o, time.time() - t
    rc, out, dur = _attempt()
    env_retry = False
    if rc not in (0, 'TIMEOUT') and any(k in out for k in ENV_ERR):
        env_retry = True
        # ★ 2026-11-16 补充：连跑 30+ 层后 Chrome 会残留/占满，
        #   单纯 sleep 3s 不够（实测「附加 保持性」连续两次传输层异常，
        #   单独跑却 3/3 通过）⇒ 重试前先清本项目的 Chrome 残留。
        try:
            subprocess.run(['powershell', '-NoProfile', '-Command',
                            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
                            "Where-Object { $_.CommandLine -match 'azur\\.diag' } | "
                            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
                           capture_output=True, timeout=60)
        except Exception:
            pass
        time.sleep(6.0)
        rc2, out2, dur2 = _attempt()
        dur += dur2
        if rc2 == 0:
            out = out2 + '\n[env-retry] 首次为传输层异常，重试通过'
            rc = 0
        else:
            out = out + '\n[env-retry] 重试仍失败（首次为传输层异常）'
            rc = rc2
    tail = '\n'.join([ln for ln in out.strip().split('\n') if ln.strip()][-12:])
    status = 'PASS' if rc == 0 else ('TIMEOUT' if rc == 'TIMEOUT' else 'FAIL')
    return {'name': name, 'script': script, 'status': status,
            'rc': rc, 'dur': round(dur, 1), 'tail': tail, 'out': out,
            'env_retry': env_retry}


def parse_counts(out):
    """从子脚本输出里抓「通过 N / 失败 M / N/A K」这类汇总行（仅用于展示）。

    ★ 2026-11-15 审查修复：6 个后期判据（l2_physics / l2_gyro / l4_gate /
      l4_touchpart / l4_type3 / l4_type1 / l4_type10）输出的是**英文**汇总
      `pass N / fail M / N/A K`，旧正则只认中文 ⇒ `ok_n/bad_n` 恒 None
      ⇒ main() 的 `real` 判定（L200，要求 isinstance(bad_n,int)）失效
      ⇒ 这几层即使真的全红，退出码也从 2（真缺陷）降成 1（环境/其它）。
      这会让「真缺陷」与「环境问题」无法区分，属判据工程缺陷。
    """
    import re
    for ln in out.split('\n'):
        m = re.search(r'通过\s*(\d+)\s*[/／]\s*失败\s*(\d+)', ln)
        if m:
            return int(m.group(1)), int(m.group(2))
        m = re.search(r'%\s*通过\s*(\d+)\s*/\s*失败\s*(\d+)', ln)
        if m:
            return int(m.group(1)), int(m.group(2))
        # 英文汇总行：`  pass 3 / fail 0 / N/A 1`
        m = re.search(r'\bpass\s+(\d+)\s*/\s*fail\s+(\d+)', ln, re.I)
        if m:
            return int(m.group(1)), int(m.group(2))
    # L1 用 "C1-1 通过 N / 失败 M / 异常 K"
    for ln in out.split('\n'):
        if 'C1-1' in ln and '通过' in ln:
            import re as _re
            m = _re.search(r'通过\s*(\d+).*?失败\s*(\d+)', ln)
            if m:
                return int(m.group(1)), int(m.group(2))
    return None, None


def main():
    args = sys.argv[1:]
    quick = '--quick' in args
    fast = '--fast' in args
    only = None
    l1_limit = 0
    for i, a in enumerate(args):
        if a == '--only' and i + 1 < len(args):
            only = set(x.strip().upper() for x in args[i + 1].split(','))
        if a == '--l1-limit' and i + 1 < len(args):
            try:
                l1_limit = int(args[i + 1])
            except Exception:
                l1_limit = 0

    print('=' * 78)
    print('Live2D 全层回归   BASE=%s' % BASE)
    print('模式: %s' % ('quick（跳过 L1 全量）' if quick else 'full'))
    if only:
        print('只跑: %s' % ','.join(sorted(only)))
    if l1_limit:
        print('L1 限制: 前 %d 个模型' % l1_limit)
    print('=' * 78)
    print()

    rows = []
    for name, script, extra, quick_ok in LAYERS:
        tag = name.split()[0]
        if only and tag not in only and name.split()[0] not in only:
            continue
        if fast and name not in FAST_CORE:
            continue
        if quick and not quick_ok:
            print('— 跳过 %-12s（quick 模式）' % name)
            continue
        print('▶ %-12s %s' % (name, script))
        r = run_one(name, script, extra, l1_limit)
        ok, bad = parse_counts(r.get('out', ''))
        r['ok_n'], r['bad_n'] = ok, bad
        rows.append(r)
        sym = {'PASS': '✅', 'FAIL': '❌', 'TIMEOUT': '⏱', 'MISSING': '∅'}[r['status']]
        extra_s = ''
        if ok is not None:
            extra_s = '  通过 %s / 失败 %s' % (ok, bad)
        print('  %s %-8s %6.1fs%s' % (sym, r['status'], r.get('dur', 0), extra_s))
        if r['status'] != 'PASS':
            for ln in r['tail'].split('\n'):
                if ln.strip():
                    print('     %s' % ln[:110])
        print()

    print('=' * 78)
    n_pass = sum(1 for r in rows if r['status'] == 'PASS')
    n_fail = sum(1 for r in rows if r['status'] not in ('PASS',))
    print('  层汇总: 通过 %d / 未通过 %d（共 %d 层）' % (n_pass, n_fail, len(rows)))
    for r in rows:
        sym = {'PASS': '✅', 'FAIL': '❌', 'TIMEOUT': '⏱', 'MISSING': '∅'}[r['status']]
        # ★ 环境抖动重试过的层要留痕（不静默），便于区分「真绿」与「重试才绿」
        tag = ' [环境重试]' if r.get('env_retry') else ''
        print('    %s %-12s %-8s %6.1fs%s'
              % (sym, r['name'], r['status'], r.get('dur', 0), tag))
    retried = [r['name'] for r in rows if r.get('env_retry')]
    if retried:
        print()
        print('  ⚠️ 本轮有 %d 层触发环境重试（传输层异常，非产品缺陷）：%s'
              % (len(retried), '、'.join(retried)))
    print()
    print('  L6 遮罩/分屏: **blocked** —— 需游戏基准（见 docs/LIVE2D_MECHANISM_SPEC.md §七/§九）')
    out = os.path.join(ROOT, '.diag', 'live2d_regression.json')
    io.open(out, 'w', encoding='utf-8').write(json.dumps(
        [{k: v for k, v in r.items() if k != 'out'} for r in rows],
        ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)

    # 退出码：FAIL 且 ok_n 存在且有失败项 ⇒ 2（真缺陷）；否则 1
    if n_fail == 0:
        return 0
    real = any(r['status'] == 'FAIL' and isinstance(r.get('bad_n'), int) and r['bad_n'] > 0
               for r in rows)
    return 2 if real else 1


if __name__ == '__main__':
    sys.exit(main())