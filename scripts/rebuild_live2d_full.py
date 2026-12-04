# -*- coding: utf-8 -*-
"""rebuild_live2d_full.py — 从 files/AssetBundles/live2d 全量重建 Live2D。

管线（2026-10 修正配方）：1) reconstruct(UnityPy)→model3/moc3/physics3/textures
  2) AssetStudioModCLI 提完整 motions（含 MB_* 复位曲线） 3) 覆盖 motion/
  4) fix_model3 修 model3。moc3/physics3 用 UnityPy 版(与 AS 等价); 不产 cdi3。
安全: 默认干跑; --yes 才动 Output/Live2D(旧目录 move 到 .diag/_old_live2d_<stamp>/ 回滚)
      --limit 样本 / --all 全量; 日志与进度 json 落 .diag(三分法判定)。
用法: py -3 scripts/rebuild_live2d_full.py --limit aersasi_2,ougen_8 --yes
      py -3 scripts/rebuild_live2d_full.py --all --yes
"""
import os, sys, argparse, shutil, subprocess, glob, json, datetime, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P

ASCLI = os.environ.get('AL_ASCLI') or r'D:\AzurLaneTools\AssetStudioCLI\AssetStudioModCLI.exe'
PY = sys.executable or 'py'
HERE = os.path.dirname(os.path.abspath(__file__))


def run(cmd, logf, cwd=None):
    s = time.time()
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors='replace', creationflags=0x08000000)
        out = (p.stdout or '') + (p.stderr or '')
    except Exception as e:
        out = f'启动失败: {e}'
        p = type('P', (), {'returncode': -1})()
    logf.write(f'$ {" ".join(map(str, cmd))}   rc={p.returncode} ({time.time()-s:.1f}s)\n')
    if out.strip():
        for ln in out.splitlines()[-40:]:
            logf.write('    ' + ln + '\n')
    logf.flush()
    return p.returncode, out


def motion_curves(mdir):
    n = c = 0
    if not os.path.isdir(mdir):
        return 0, 0
    for f in os.listdir(mdir):
        if not f.endswith('.motion3.json'):
            continue
        n += 1
        try:
            c += len(json.load(open(os.path.join(mdir, f), encoding='utf-8')).get('Curves', []))
        except Exception:
            pass
    return n, c

def find_as_motions(tmp):
    base = os.path.join(tmp, 'Live2DOutput', 'Assets', 'ArtResource', 'Live2d')
    hits = glob.glob(os.path.join(base, '*', '*', 'motions'))
    return hits[0] if hits else None


def check_prereq():
    if not os.path.isfile(ASCLI):
        sys.exit(f'[FATAL] 找不到 AssetStudioModCLI: {ASCLI}（设 AL_ASCLI）')
    if not os.path.isdir(P.LIVE2D_SRC):
        sys.exit(f'[FATAL] 源目录不存在: {P.LIVE2D_SRC}')
    print(f"[*] 源 bundle 数 = {len(os.listdir(P.LIVE2D_SRC))}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--limit', help='逗号分隔模型名，样本验证')
    ap.add_argument('--yes', action='store_true', help='执行（默认干跑）')
    ap.add_argument('--skip-reconstruct', action='store_true')
    ap.add_argument('--skip-as', action='store_true')
    ap.add_argument('--skip-fix', action='store_true')
    # 2026-11-02 新增三段（状态机表 / 权威交互配置 / 状态参数推断）
    ap.add_argument('--skip-anim-state', action='store_true',
                    help='跳过 AnimatorController → anim_state.json（回落/循环真源）')
    ap.add_argument('--skip-l2d-map', action='store_true',
                    help='跳过 ship_l2d → ship_l2d_map.json（回落目标/门控/联动/平滑真源）')
    ap.add_argument('--skip-state-params', action='store_true',
                    help='跳过 infer_state_params（跨状态量推断兜底）')
    ap.add_argument('--skip-fades', action='store_true',
                    help='跳过 anim_state.fades → motion3 Meta 回写（默认必须跑：'
                         'extract_motions 把 FadeInTime 写死 0，不跑则动作全硬切）')
    args = ap.parse_args()

    check_prereq()
    if not (args.all or args.limit):
        print('[*] 用 --all 或 --limit a,b'); return

    names = sorted(os.listdir(P.LIVE2D_SRC)) if args.all else \
        [x.strip() for x in args.limit.split(',') if x.strip()]
    missing = [n for n in names if not os.path.isfile(os.path.join(P.LIVE2D_SRC, n))]
    if missing:
        sys.exit(f'[FATAL] 源里找不到: {missing}')

    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    bak = os.path.join(P.ROOT, '.diag', f'_old_live2d_{stamp}')
    logp = os.path.join(P.ROOT, '.diag', f'rebuild_live2d_full_{stamp}.log')
    prov = {'stamp': stamp, 'names': names, 'status': {}, 'as_curves_total': 0}

    # 🔴 2026-11-02 加固：`--skip-reconstruct` 与备份回收**互相冲突**。
    #    备份逻辑无条件把 Output/Live2D/* move 到 .diag，然后按需重建；
    #    一旦 skip 了重建，目录就被搬空且**没有内容回填** —— 实测把唯一的
    #    样本模型 ougen_8 整个搬走，页面 modelLoaded=false、白屏。
    #    ⇒ 跳过重建时**直接拒绝执行**（真要这么干，请自己动手，别让工具搬空产物）。
    if args.skip_reconstruct and args.yes:
        sys.exit('[FATAL] --skip-reconstruct 会先备份回收再跳过重建 ⇒ 产物被搬空。\n'
                 '        只想跑后半段（anim_state / l2d_map / state_params）请直接跑对应脚本；\n'
                 '        确实要跳过重建，请加 --yes 之外的组合或手工处理备份。')
    lg = open(logp, 'w', encoding='utf-8', errors='replace')
    print(f'[*] {len(names)} 模型 | 日志: {os.path.relpath(logp, P.ROOT)}')
    def track(t):
        lg.write(f'# {time.strftime("%H:%M:%S")} [{t}]\n'); lg.flush()

    if not args.yes:
        for n in names:
            print('    - ' + n +
                  ('(已存在→备份重建)' if os.path.isdir(os.path.join(P.LIVE2D_OUT, n)) else '(新建)'))
        print('[*] 干跑完成，加 --yes 执行'); lg.close(); return

    # ---- 备份回收 ----
    if args.all:
        if os.path.isdir(P.LIVE2D_OUT):
            os.makedirs(bak, exist_ok=True)
            for ent in os.listdir(P.LIVE2D_OUT):
                shutil.move(os.path.join(P.LIVE2D_OUT, ent), os.path.join(bak, ent))
            print(f'[+] 回收整个 Output/Live2D → {os.path.relpath(bak, P.ROOT)}')
        os.makedirs(P.LIVE2D_OUT, exist_ok=True)
    else:
        for n in names:
            mdir = os.path.join(P.LIVE2D_OUT, n)
            if os.path.isdir(mdir):
                os.makedirs(os.path.dirname(os.path.join(bak, n)), exist_ok=True)
                shutil.move(mdir, os.path.join(bak, n))

    # ---- 1. reconstruct ----（--all 一次进程；--limit 必须逐模型，因 --name 重复会被 argparse 只取最后一个）
    if not args.skip_reconstruct:
        track('reconstruct')
        if args.all:
            run([PY, os.path.join(HERE, 'reconstruct_live2d.py'), '--all'], lg, cwd=P.ROOT)
        else:
            for n in names:
                run([PY, os.path.join(HERE, 'reconstruct_live2d.py'), '--name', n], lg, cwd=P.ROOT)
        for n in names:
            if os.path.isfile(os.path.join(P.LIVE2D_OUT, n, f'{n}.model3.json')):
                prov['status'][n] = prov['status'].get(n, {}) | {'reconstruct': 'ok'}

    # ---- 2. AS motions ----
    if not args.skip_as:
        track('as-motions')
        for n in names:
            try:
                bundle = os.path.join(P.LIVE2D_SRC, n)
                tmp = os.path.join(P.ROOT, '.diag', f'_as_tmp_{stamp}', n)
                if os.path.isdir(tmp):
                    shutil.rmtree(tmp)
                rc, _ = run([ASCLI, bundle, '-m', 'live2d', '-o', tmp], lg)
                mdir = os.path.join(P.LIVE2D_OUT, n, 'motion')
                os.makedirs(mdir, exist_ok=True)
                am = find_as_motions(tmp)
                if not am or not os.listdir(am):
                    prov['status'][n] = prov['status'].get(n, {}) | {'as': 'FAIL-无motions'}
                    lg.write(f'[WARN] {n}: AS 无 motions {am}\n'); continue
                for f in glob.glob(os.path.join(am, '*.motion3.json')):
                    shutil.copy2(f, os.path.join(mdir, os.path.basename(f)))
                an, ac = motion_curves(mdir)
                prov['as_curves_total'] += ac
                prov['status'][n] = prov['status'].get(n, {}) | {'as': 'ok', 'as_curves': ac, 'as_motions': an}
                lg.write(f'[AS] {n}: {an} motions / {ac} 曲线\n')
                shutil.rmtree(tmp, ignore_errors=True)
            except Exception as e:
                lg.write(f'[AS-ERR] {n}: {e}\n')
                prov['status'][n] = prov['status'].get(n, {}) | {'as': 'EXC:' + str(e)[:60]}

    # ---- 3. fix_model3 ----
    if not args.skip_fix:
        track('fix_model3')
        run([PY, os.path.join(HERE, 'fix_model3.py')], lg, cwd=P.ROOT)

    # ---- 4. 状态机调度表（AnimatorController → anim_state.json）----
    # 🔴 2026-11-02 新增。产出的是**回落/循环/调度的真源**，前端
    #    `animDispatch(key, ActionId=1, idle=N)` 全靠它。此前流水线不跑它 ⇒
    #    「新角色没有 anim_state.json ⇒ 回落退化成按名字猜 idleGroup」。
    # ⚠️ 逐模型 `--name` 每次都会覆写 anim_state.json（见该脚本 main() 的落盘方式），
    #    所以最后必须再跑一次 `--all` 聚合，否则只会留下最后一个模型。
    track('anim_state')
    if not args.skip_anim_state:
        for n in names:
            run([PY, os.path.join(HERE, 'extract_anim_state.py'), '--name', n], lg, cwd=P.ROOT)
        run([PY, os.path.join(HERE, 'extract_anim_state.py'), '--all'], lg, cwd=P.ROOT)

    # ---- 4.5 动作转场时长回写（2026-12-04 新增）----
    # 🔴 为什么必须有这一步：`extract_motions.py` 把 Meta.FadeInTime/FadeOutTime
    #    全局写死 0（官方 motion3 的"格式样子"），游戏真实转场时长在
    #    Animator 的 m_TransitionDuration，由 extract_anim_state 落到
    #    anim_state.json[model].fades。**没有人把它写回 motion3 ⇒ 全部动作硬切**，
    #    观感 = "动作衔接不丝滑"（用户实测报过）。
    # ⚠️ 必须排在 anim_state 之后、且原地写 Output/Live2D（该脚本的 --out 只改写入目录，
    #    读的还是 LIVE2D_OUT，跨目录跑会因"读到旧值判定无需修改"而空转 —— 实测假绿）。
    if not args.skip_fades:
        track('motion_fades')
        run([PY, os.path.join(HERE, 'diag', 'apply_motion_fades.py'), '--all'], lg, cwd=P.ROOT)

    # ---- 5. 权威交互配置（ship_l2d → ship_l2d_map.json）----
    # 🔴 2026-11-02 新增。这是「回落目标 fallback_idle / 触发门控 enable+ignore /
    #    跨状态量 listener_data / 参数联动 relation_parameter / 平滑 smooth /
    #    第二层门控 react_condition」的唯一数据源。不依赖单个模型 ——
    #    它读 inputs/azdata 全表，一次生成全部 111 个模型的映射。
    if not args.skip_l2d_map:
        track('ship_l2d_map')
        run([PY, os.path.join(HERE, 'build_ship_l2d_map.py')], lg, cwd=P.ROOT)

    # ---- 6. 跨状态参数推断（兜底）----
    # 🔴 2026-11-02 新增。真源 `listener_data` 只覆盖 59 行 / 22 模型，
    #    其余模型的状态量靠「动作曲线末帧」推断。前端是**真源优先、推断兜底**，
    #    这一步不能省，否则那些模型回待机会丢唇印/装扮状态。
    if not args.skip_state_params:
        track('infer_state_params')
        run([PY, os.path.join(HERE, 'infer_state_params.py'), '--all', '--write'], lg, cwd=P.ROOT)

    track('done')
    okm = [k for k, v in prov['status'].items() if v.get('as') == 'ok']
    prov['summary'] = {'total': len(names), 'as_ok': len(okm),
                       'as_curves_total': prov['as_curves_total']}
    with open(os.path.join(P.ROOT, '.diag', f'rebuild_progress_{stamp}.json'), 'w', encoding='utf-8') as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
    print(f'[SUMMARY] total={len(names)} as_ok={len(okm)} 总曲线={prov["as_curves_total"]}')
    lg.close()


if __name__ == '__main__':
    main()
