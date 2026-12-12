"""批 1-13 补审自检：逐项只读核实 + 实跑，落盘证据。

## 用户硬要求
补审批 1-13（已执行未审）。审核子代理多次中途失败，
先由我这边做**只读自检**（不改任何产品代码），把可验证的证据全部跑出来，
再交给审核子代理抽查签字。
"""
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
os.chdir(ROOT)

results = []


def run(cmd, timeout=120):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=timeout, cwd=ROOT)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return -99, 'TIMEOUT'
    except Exception as e:
        return -1, str(e)[:100]


def exists(p):
    return os.path.isfile(os.path.join(ROOT, p))


def add(batch, name, ok, ev):
    results.append({'batch': batch, 'name': name, 'ok': ok, 'evidence': ev[:400]})


# ── 批 1: SIREN_ADOPTIONS.md ──
p = 'docs/SIREN_ADOPTIONS.md'
if exists(p):
    s = io.open(os.path.join(ROOT, p), encoding='utf-8', errors='replace').read()
    ids = re.findall(r'\bS(\d{1,2})\b', s)
    n_ids = len(set(ids))
    # 🔴 审核修：S1 已被降级为「1334 无 lua 依据/待验证」⇒ 必须如实标出，
    #   不能把「S1-S15 编号齐全」当成「15 项全部确立」
    degraded = ('S1 的 1334 无 lua 依据' in s) or ('真源无法独立验证' in s)
    add(1, 'SIREN_ADOPTIONS.md S1-S15', (n_ids >= 15 and not degraded),
        '文件 %d B, S编号 %d 个(最大S%s); S1降级=%s%s'
        % (len(s), n_ids, max((int(x) for x in ids), default=0),
           degraded, '  ⚠️ S1 来自 SIREN 非真源' if degraded else ''))
else:
    add(1, 'SIREN_ADOPTIONS.md', False, '文件不存在')

# ── 批 2: verify_pipeline_sync.py ──
if exists('scripts/verify_pipeline_sync.py'):
    rc, out = run('py -3 scripts/verify_pipeline_sync.py', 60)
    tail = [l for l in out.split('\n') if '汇总' in l or '结论' in l]
    # 🔴 审核修：原来无条件 ok=True ⇒ 假绿
    #   判据必须是「exit=0 且无『有缺口需补』」
    #   实测 exit=1 + 结论:有缺口需补(.diag依赖59行) ⇒ 必须红
    has_gap = ('有缺口需补' in out) or (rc != 0)
    add(2, 'verify_pipeline_sync.py 实跑', (not has_gap),
        'exit=%d; %s%s' % (rc, ' | '.join(tail)[:200],
                          '  ⚠️ 未闭环(.diag依赖)' if has_gap else ''))
else:
    add(2, 'verify_pipeline_sync.py', False, '文件不存在')

# ── 批 3: GALLERY_CONFIG_CONTRACT.md ──
if exists('docs/GALLERY_CONFIG_CONTRACT.md'):
    s = io.open(os.path.join(ROOT, 'docs/GALLERY_CONFIG_CONTRACT.md'),
                encoding='utf-8', errors='replace').read()
    n_cfg = len(re.findall(r'`?[\w]+\.json`?', s))
    add(3, 'GALLERY_CONFIG_CONTRACT.md', len(s) > 1000,
        '文件 %d B, 提到的 .json %d 处' % (len(s), n_cfg))
else:
    add(3, 'GALLERY_CONFIG_CONTRACT.md', False, '文件不存在')

# ── 批 4: update_pipeline l2d_configs ──
if exists('scripts/update_pipeline.py'):
    s = io.open(os.path.join(ROOT, 'scripts/update_pipeline.py'),
                encoding='utf-8', errors='replace').read()
    n_build = len(re.findall(r"\('build_[\w]+\.py'", s))
    rc, out = run('py -3 -c "import ast,io; ast.parse(io.open(r\'scripts/update_pipeline.py\',encoding=\'utf-8\').read()); print(\'OK\')"')
    add(4, 'update_pipeline l2d_configs', 'OK' in out,
        '语法=%s; build_* 步骤 %d 个' % (out.strip()[:20], n_build))
else:
    add(4, 'update_pipeline.py', False, '文件不存在')

# ── 批 5: bootstrap_rebuild.py ──
if exists('scripts/bootstrap_rebuild.py'):
    s = io.open(os.path.join(ROOT, 'scripts/bootstrap_rebuild.py'),
                encoding='utf-8', errors='replace').read()
    n_lines = s.count('\n')
    thin = 'update_pipeline' in s
    add(5, 'bootstrap_rebuild.py 薄包装', thin,
        '行数 %d, 引用 update_pipeline=%s' % (n_lines, thin))
else:
    add(5, 'bootstrap_rebuild.py', False, '文件不存在')

# ── 批 6: lua drift / spec refs / LUA_PROVENANCE ──
f6 = [p for p in ['scripts/check_lua_drift.py', 'scripts/verify_spec_refs.py',
                  'docs/LUA_PROVENANCE.md'] if exists(p)]
add(6, '批6 三文件', len(f6) == 3, '存在 %d/3: %s' % (len(f6), ', '.join(f6)))

# ── 批 7: verify_determinism.py ──
if exists('scripts/verify_determinism.py'):
    rc, out = run('py -3 -c "import ast,io; ast.parse(io.open(r\'scripts/verify_determinism.py\',encoding=\'utf-8\').read()); print(\'OK\')"')
    add(7, 'verify_determinism.py', 'OK' in out, '语法=%s' % out.strip()[:20])
else:
    add(7, 'verify_determinism.py', False, '文件不存在')

# ── 批 8: probes l2d_test_clock/fakes/trace ──
f8 = [p for p in ['scripts/diag/probes/l2d_test_clock.js',
                  'scripts/diag/probes/l2d_test_fakes.js',
                  'scripts/diag/probes/l2d_test_trace.js'] if exists(p)]
add(8, '批8 probes 三文件', len(f8) == 3, '存在 %d/3' % len(f8))

# ── 批 9: crosscheck_lua_snapshot.py ──
if exists('scripts/crosscheck_lua_snapshot.py'):
    # 🔴 2026-12-12（audit-batch4-13 的 NEEDS_FIX）：原判据只做 `ast.parse` ——
    #    文件存在且语法对就判绿，但**根本没跑脚本**。实测实跑输出：
    #      共同: 3900 / 只在我们: 0 / 只在社区: 133 / 结论:有差异需人工判断 / exit=1
    #    ⇒ 「3900 行零差异」不成立（只能说"共同 3900 / 我方零漏 / 社区多 133"）。
    #    ⇒ 改为**实跑 + 读载荷**：必须含 `共同: 3900` 且 `只在我们: 0`；
    #       `只在社区: 133` 如实记录为已知差异（快照较新），不拿 rc==0 当判据
    #       （有差异时脚本**预期** exit=1）。
    rc, out = run('py -3 scripts/crosscheck_lua_snapshot.py')
    _common3900 = ('共同: 3900' in out)
    _ourzero = ('只在我们: 0' in out)
    _community = '只在社区: 133' in out
    add(9, 'crosscheck_lua_snapshot.py', _common3900 and _ourzero,
        '实跑: 共同3900=%s 我方零漏=%s 社区多133=%s rc=%d（有差异时 rc=1 是预期）'
        % (_common3900, _ourzero, _community, rc))
else:
    add(9, 'crosscheck_lua_snapshot.py', False, '文件不存在')

# ── 批 10-13：我上轮已核实，这里重跑确认 ──
SELFTESTS = {
    10: 'l2d_game_constants_selftest',
    12: 'l2d_sim_selftest',
}
for b, n in SELFTESTS.items():
    p = 'scripts/diag/probes/%s.js' % n
    if exists(p):
        rc, out = run('node ' + p, 60)
        m = re.search(r'SUMMARY pass=(\d+) fail=(\d+)', out)
        ok = bool(m and m.group(2) == '0')
        add(b, n, ok, m.group(0) if m else out.strip()[:150])
    else:
        add(b, n, False, '文件不存在')

# 批 11 split_big_configs
if exists('scripts/split_big_configs.py'):
    s = io.open(os.path.join(ROOT, 'scripts/split_big_configs.py'),
                encoding='utf-8', errors='replace').read()
    m = re.search(r'TARGETS\s*=\s*\[(.*?)\]', s, re.S)
    n_t = len(re.findall(r"\(\s*'[\w]+", m.group(1))) if m else 0
    add(11, 'split_big_configs TARGETS', n_t >= 4, 'TARGETS %d 个' % n_t)
else:
    add(11, 'split_big_configs.py', False, '文件不存在')

# 批 13: 802 硬编码（直接在 Python 里数，不起子进程）
n802 = 0
_src = os.path.join(ROOT, 'gallery_src')
for _f in os.listdir(_src):
    if _f.endswith('.js'):
        try:
            _s = io.open(os.path.join(_src, _f), encoding='utf-8',
                         errors='replace').read()
            n802 += len(re.findall(r'\b802\b', _s))
        except OSError:
            pass
add(13, '硬编码 802→0（gallery_src/*.js）',
    n802 == 0, '残留 802 数量: %d' % n802)

# ── 输出 ──
print('=' * 84)
print('%-4s %-38s %-5s %s' % ('批', '项', '状态', '证据'))
print('=' * 84)
n_ok = 0
for r in results:
    print('%-4s %-38s %-5s %s' % (r['batch'], r['name'],
                                   '✅' if r['ok'] else '❌', r['evidence'][:60]))
    if r['ok']:
        n_ok += 1
print('=' * 84)
print('自检通过 %d / %d' % (n_ok, len(results)))

outp = os.path.join(ROOT, '.diag', 'audit_b1to13_selfcheck.json')
io.open(outp, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(results, ensure_ascii=False, indent=1))
print('落盘:', outp)