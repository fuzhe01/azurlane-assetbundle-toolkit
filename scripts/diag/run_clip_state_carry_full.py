#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全库生成 clip_state_carry：两步串行（量程表 → 分类）。

步骤：
  ① build_moc3_param_ranges.py --all   从 264 个 moc3 提 min/max/default
  ② build_clip_state_carry.py --all --write   按 SIREN 两级判定分类并写回

日志落 .diag/clip_state_carry_full.log，进度落 .diag/clip_state_carry_full_progress.json。
"""
import io
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# 本文件在 scripts/diag/ 下 ⇒ 向上三层才是仓库根
# （第一版只上溯两层，ROOT 落成 scripts/，.diag/ 写不进去直接 FileNotFoundError）
PY = sys.executable or 'py'
LOG = os.path.join(ROOT, '.diag', 'clip_state_carry_full.log')
PROG = os.path.join(ROOT, '.diag', 'clip_state_carry_full_progress.json')


def log(msg):
    line = '[%s] %s' % (time.strftime('%H:%M:%S'), msg)
    print(line, flush=True)
    with io.open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def write_prog(**kw):
    d = {}
    if os.path.exists(PROG):
        try:
            d = json.load(io.open(PROG, encoding='utf-8'))
        except Exception:
            d = {}
    d.update(kw)
    d['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    io.open(PROG, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(d, ensure_ascii=False, indent=1))


def run(step, args):
    log('▶ %s: %s' % (step, ' '.join(args)))
    t0 = time.time()
    p = subprocess.run([PY] + args, cwd=ROOT, capture_output=True,
                       text=True, errors='replace')
    el = time.time() - t0
    out = (p.stdout or '') + (p.stderr or '')
    with io.open(LOG, 'a', encoding='utf-8') as f:
        for ln in out.splitlines()[-60:]:
            f.write('    ' + ln + '\n')
    log('◀ %s rc=%d (%.1fs)' % (step, p.returncode, el))
    return p.returncode, out


def main():
    if os.path.exists(LOG):
        os.remove(LOG)
    log('=== 全库 clip_state_carry 开始 ===')
    write_prog(stage='start', done=False)

    # ① 量程表
    write_prog(stage='ranges')
    rc1, out1 = run('moc3_param_ranges',
                    ['scripts/build_moc3_param_ranges.py'])
    if rc1 != 0:
        log('❌ 量程表失败，终止')
        write_prog(stage='ranges_failed', done=True)
        return 1
    try:
        nr = len(json.load(io.open(
            os.path.join(ROOT, 'Output', 'gallery_v2', 'moc3_param_ranges.json'),
            encoding='utf-8')))
    except Exception:
        nr = -1
    log('量程表覆盖模型: %d' % nr)
    write_prog(stage='ranges_done', ranges_models=nr)

    # ② 分类
    write_prog(stage='classify')
    rc2, out2 = run('clip_state_carry',
                    ['scripts/build_clip_state_carry.py', '--all', '--write'])
    if rc2 != 0:
        log('❌ 分类失败')
        write_prog(stage='classify_failed', done=True)
        return 1

    # ③ 汇总校验
    try:
        mcp = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json')
        d = json.load(io.open(mcp, encoding='utf-8'))
        models = d.get('models') or {}
        n_has = sum(1 for v in models.values() if v.get('clip_state_carry'))
        n_total = len(models)
        state_union = set()
        carry_union = set()
        for v in models.values():
            csc = v.get('clip_state_carry') or {}
            for c in csc.values():
                for p, val in (c.get('state') or {}).items():
                    if isinstance(val, list) and val and val[0] != 0:
                        state_union.add(p)
                for p in (c.get('carry') or {}):
                    carry_union.add(p)
        log('写回模型: %d / %d' % (n_has, n_total))
        log('全库 statePids 并集: %d   carry 并集: %d'
            % (len(state_union), len(carry_union)))
        write_prog(stage='done', done=True, models_has=n_has,
                   models_total=n_total,
                   state_union=len(state_union),
                   carry_union=len(carry_union))
    except Exception as e:
        log('汇总失败: %s' % e)
        write_prog(stage='summary_failed', done=True)
        return 1

    log('=== 全部完成 ===')
    return 0


if __name__ == '__main__':
    sys.exit(main())