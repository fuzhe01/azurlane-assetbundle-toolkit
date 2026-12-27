# -*- coding: utf-8 -*-
"""资产更新流水线编排器：把 WF-15 的 11 步变成一条命令跑到「待你确认」，第二条命令签字换入。
界面上的「资产更新控制台」是本文件薄薄一层壳，逻辑都在这。

    py -3 scripts/update_pipeline.py --plan                 # 只读：这次更新会动什么
    py -3 scripts/update_pipeline.py                        # 跑到 review 就停（不碰正式产物）
    py -3 scripts/update_pipeline.py --approve meta live2d  # 签字放行指定 live 阶段
    py -3 scripts/update_pipeline.py --full                 # 显式全量（先报预计耗时再要确认）

三条不可妥协的设计（都是踩出来的，改这个文件前先读）：

1. **退出码不作通过证据。** `export_cue_audio` / `make_thumbs` / `fix_model3` /
   `compose_paintings_v2` / `l2d_motion_audit` /
   `spine_parts_prefab_diff` / `voice_gap_audit` / `run_cg_export` 这 8 个
   **失败时照样 exit 0**。所以每个阶段自带 `judge()`：数汇总行、或跑对应的 gate 脚本。
   没有判据的阶段一律标 `judge=None` 并在报告里写明「未证」，不许算通过。
   （`extract_spine_v2` 原也在此列，2026-10-07 起失败即非零退出；本阶段判据照旧数 `✗` 行，
   因为还要靠那份清单拿失败皮肤名。）
2. **写向优先 argv；只有 env 通道的脚本必须把注入值打出来。**
   `build_gallery_index.py`(GALLERY_OUT_DIR) / `fix_model3.py`(L2D_OUT_DIR) /
   `make_thumbs.py` / `deploy_gallery.py` 没有 argv 通道 —— 2026-09-24 那次
   269 个模型被原地覆写，就是因为脱离进程下 env 能不能被子进程读到**不可复现**（§25）。
3. **覆写一批产物之前先扫硬链接。** 历史上做过逐字节去重，共享 inode 的两个名字
   「写一个变两个」，会让修复看起来失效（§64）。`live` 阶段前强制 `scan_hardlinks()`。

阶段分三档：
  read   —— 只读，永远自动跑
  staged —— 只写 `.diag/pipeline/`，天然安全，自动跑
  live   —— 写 `Output/` 或 `files/`，**必须 --approve 点名放行**
"""
import argparse
import datetime as dt
import glob
import hashlib
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P            # 仓库根的唯一出口；AL_ASSETS_ROOT 可整体换机器
ROOT = P.ROOT
PY = sys.executable
AB = P.AB
OUT = P.OUT
WORK = P.WORK                # 本工具唯一的落盘区
STATE = os.path.join(WORK, 'pipeline_state.json')
ENV = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')


def log(m):
    print(f'[{time.strftime("%H:%M:%S")}] {m}', flush=True)


# ---------------------------------------------------------------- 基础设施
PROG_RE = re.compile(r'(进度|\d+\s*/\s*\d+|完成|失败|合计|SUMMARY|✓|✗|\[\d+\s*/\s*\d+\])')


def kill_tree(pid, why=''):
    """杀**整棵**进程树。只杀直接子进程的话，起 Chrome 的那些脚本会漏一树 chrome
    在机器上（§50：16 个进程把可用内存压到 1.1GB）。"""
    try:
        subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'],
                       capture_output=True, timeout=60, creationflags=0x08000000)
    except Exception as e:
        log(f'  ⚠️ taskkill pid={pid} 失败 {type(e).__name__}: {e}（{why}）')


def run(argv, cwd=ROOT, timeout=None, echo=None, beat=2.5):
    """跑一个子命令，返回 (退出码, stdout, stderr)，**并且边跑边把进度吐给自己的 stdout**。

    两件事都是踩出来的，别再改回去：
    ① 原先是 `subprocess.run(capture_output=True, creationflags=0x08000000)` —— 子进程的输出要等它整个跑完才
       一次性可见，而面板只看得到本进程的 stdout ⇒ 依赖表那 43 分钟里界面一个字都不
       动，看着就是死掉。现在两条流各一个线程读，逐行决定"转出去 / 计入抑制"。
    ② 原先超时由 `subprocess.run(timeout=, creationflags=0x08000000)` 兜，它只杀直接子进程 ⇒ 起 Chrome 的脚本
       超时会漏整棵树。现在超时走 kill_tree，并照旧抛 TimeoutExpired 让阶段判红。
    """
    p = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding='utf-8',
                         errors='replace', env=ENV, bufsize=1, creationflags=0x08000000)
    q = queue.Queue()

    def pump(name, stream):
        try:
            for ln in stream:
                q.put((name, ln.rstrip('\r\n')))
        except Exception as e:                       # 流被杀时会抛，属正常收尾
            q.put((name, f'!! 读 {name} 失败 {type(e).__name__}'))
        finally:
            q.put((name, None))

    threading.Thread(target=pump, args=('o', p.stdout), daemon=True).start()
    threading.Thread(target=pump, args=('e', p.stderr), daemon=True).start()
    out, err, done = [], [], 0
    t0 = time.time()
    drop, last = 0, 0.0
    beat_at = t0
    timed_out = False
    while done < 2:
        try:
            name, ln = q.get(timeout=0.4)
        except queue.Empty:
            now = time.time()
            if timeout is not None and now - t0 > timeout:
                timed_out = True
                kill_tree(p.pid, f'{argv[-3:]} 超时 {timeout}s')
                log(f'  ⏱ 超时 {timeout}s ⇒ 已 taskkill 整棵进程树 pid={p.pid}')
                break
            # **静默心跳**：有些被调脚本从头到尾只打一行（或干脆不打），
            # 那 43 分钟里前台就会看着像死掉。没转发行也要定期报"还在跑"。
            if now - beat_at >= 25:
                beat_at = now
                log(f'    · …pid={p.pid} 已 {int(now - t0)} 秒无新输出，仍在跑'
                    f'（{" ".join(str(a) for a in argv[1:3])}）')
            continue
        if ln is None:
            done += 1
            continue
        (out if name == 'o' else err).append(ln)
        hit = bool(echo) and any(k in ln for k in echo)
        now = time.time()
        if hit or (PROG_RE.search(ln) and now - last >= beat):
            if drop:
                log(f'    …（以上抑制 {drop} 行）')
                drop = 0
            log(('    | ' if hit else '    · ') + ln[:180])
            last = now
            beat_at = now
        else:
            drop += 1
    if drop:
        log(f'    …（抑制 {drop} 行）')
    try:
        rc = p.wait(timeout=120)
    except Exception:
        kill_tree(p.pid, '收尾等待超时')
        rc = p.wait()
    if timed_out:
        raise subprocess.TimeoutExpired(argv, timeout)
    return rc, '\n'.join(out), '\n'.join(err)


def count(d, pat):
    return len([p for p in glob.glob(os.path.join(d, pat))]) if os.path.isdir(d) else -1


def gamecfg_stamp():
    """`inputs/gamecfg` 这一批权威表的指纹：逐个表的 size+mtime，按文件名排序后再哈希。

    为什么必须有它（2026-10-17 23:20，§157）：原指纹只算"源包数 + 依赖表"，
    **不含配置表**。于是 `cfg.publish` 把 `ship_skin_template` 从 2865 行刷成 2871 行之后，
    指纹一个字没变 ⇒ 第 3 步那 7 个阶段的"同指纹已完成"缓存全部命中、全部判绿，
    而它们的产物（`ship_meta.json` / `skin_voice.json` / `Output/Audio`）还是按旧表算的：
    实测 `ship_meta` 与 `skin_voice` 里都没有 `aerjiliya_4`、`cv-90302` 仍是 58/70 条。
    用户看到的是"表同步成功了，但皮肤名字和语音一点没变"。

    用 size+mtime 而不是逐字节哈希：这些表有 5MB 上下，每次轮询都全读一遍太浪费；
    真正会改它们的是 `cfg.publish`，它必然改 mtime。
    """
    d = os.path.join(ROOT, 'inputs', 'gamecfg')
    parts = []
    try:
        for fn in sorted(os.listdir(d)):
            # ⚠️ `bg_*` 是 labels / 背景标注阶段的**产物**（bg_series_labels / bg_char_flags…），
            # 不是 meta/立绘/索引链的输入。把它们算进 `cfg=` 会让 labels 跑在最后时
            # **反向作废**前面的 swap-in/derive：2026-10-23 实测日志 4/4、面板 2/4。
            if (not fn.endswith('.json') or fn == 'MANIFEST.json'
                    or fn.startswith('bg_')):
                continue
            p = os.path.join(d, fn)
            stt = os.stat(p)
            parts.append(f'{fn}:{stt.st_size}:{int(stt.st_mtime)}')
    except OSError:
        return 'none'
    return hashlib.md5('|'.join(parts).encode('utf-8')).hexdigest()[:10] if parts else 'none'


def fingerprint(include_cfg=True):
    """这次更新的输入指纹：源包总数 + 依赖表哈希（+ 配置表指纹）。用来判断"同一批输入是否已跑过"。

    ⚠️ 少算一项就会造出"假绿灯"：见 `gamecfg_stamp()` 的注释（§157）。

    `include_cfg=False` 专供 **产出配置表的那几个阶段**（`cfg.*`）用：
    它们的工作**就是**改写 `inputs/gamecfg`，所以不能被"配置表变了"这条信号波及 ——
    否则 `cfg.publish` 刚写完表，指纹当场变掉，下一次跑连它自己和前面三个
    `cfg.*` 一起作废重跑（实测一次 12 分钟白跑）。反过来，下游阶段
    （`deps`/`meta`/`audio`/…）必须用全指纹：表变了它们的产物就该重算。
    """
    n = sum(len(f) for _, _, f in os.walk(AB)) if os.path.isdir(AB) else 0
    dm = os.path.join(OUT, 'dependency_manifest.json')
    h = hashlib.md5(open(dm, 'rb').read()).hexdigest()[:10] if os.path.isfile(dm) else 'none'
    base = f'bundles={n} deps={h}'
    return f'{base} cfg={gamecfg_stamp()}' if include_cfg else base


def stage_fp(s):
    """这个阶段该用哪条指纹判缓存命中（§157）。

    `cfg.*`（产出配置表的四个阶段）用不含 `cfg=` 的那条：它们改写 `inputs/gamecfg`，
    若把 `cfg=` 算进去，`cfg.publish` 刚写完表指纹就变 ⇒ 自己与前面三个阶段
    下一轮全部作废（实测一次 12 分钟白跑）。其余阶段用全指纹。
    """
    return fingerprint(include_cfg=not getattr(s, 'produces_cfg', False))


def stage_by_key(key):
    """按 key 找阶段定义。`STAGES` 在本文件后半段才定义，故用 globals() 容错。"""
    for s in globals().get('STAGES') or ():
        if s.key == key:
            return s
    return None


def stage_fp_by_key(key):
    """按阶段 key 取该阶段的指纹；认不出来的 key 保守用全指纹。"""
    s = stage_by_key(key)
    return stage_fp(s) if s is not None else fingerprint()


def base_of(fp):
    """指纹里**不含配置表**的那半（`bundles=N deps=H`）。

    它是"换了一批源包"这个大事件的信号：变了就该保守地全部重判。
    只有 `cfg=` 变（配置表刷新）时**不**整体作废 ——
    逐阶段的指纹比较会自己判出哪些该重跑（§157）。
    """
    return ' '.join((fp or '').split(' ')[:2])


def rejudge_state(st, cur_fp=None):
    """把一份旧状态按**新指纹规则**重新过滤一遍，返回 (新状态, 保留的, 作废的)。

    什么时候需要：指纹的算法本身改了（比如 2026-10-17 23:20 才发现漏了 `inputs/gamecfg`），
    盘上已有状态是按老规则盖章的，直接整份作废会把**刚跑完的阶段也一起清掉**
    —— 那一刻 `cfg.*` 四步刚花了 12 分钟。而它们其实完全有效：
    产出配置表的阶段用的正是不含 `cfg=` 的那条指纹。

    只清"该重跑的那些"，保留的原地不动。这是一次性迁移，
    之后每轮都由 `stage_fp` 比较自然维持。

    ⚠️ 指纹只能算**一次**：`fingerprint()` 要 walk 9 万多个源包（实测 0.25 秒/次）。
    旧版这里对每个条目调两次 `stage_fp_by_key()`（一次进 keep/drop、一次进 out），
    20 条 verdict + 6 条 done 的完整状态实测 **46 次 walk / 11.25 秒**，每次启动都白等。
    现在先按"要不要带 cfg="各算一次（最多两次），再逐条比较。
    """
    fp = cur_fp or fingerprint()
    st = dict(st or {})
    fps = {True: fp}                     # True = 全指纹（含 cfg=）
    def want(k):
        s = stage_by_key(k)
        inc = not (s and s.produces_cfg)
        if inc not in fps:
            fps[inc] = fingerprint(include_cfg=inc)
        return fps[inc]
    out, keep, drop = {}, [], []
    for k, v in (st.get('verdict') or {}).items():
        if v.get('fingerprint') == want(k):
            out[k] = v
            keep.append(k)
        else:
            drop.append(k)
    dkeep, ddrop = [], []
    done = {}
    for k, v in (st.get('done') or {}).items():
        if v.get('fingerprint') == want(k):
            done[k] = v
            dkeep.append(k)
        else:
            ddrop.append(k)
    st['fingerprint'] = fp
    st['done'] = done
    st['verdict'] = out
    return st, keep + dkeep, drop + ddrop


def scan_hardlinks(paths):
    """返回这批路径里 st_nlink>1 的（= 去重留下的共享 inode，覆写会连坐）。"""
    out = []
    for p in paths:
        try:
            if os.stat(p).st_nlink > 1:
                out.append(p)
        except OSError:
            pass
    return out


# ---------------------------------------------------------------- 阶段定义
class Stage:
    def __init__(self, key, title, tier, fn, judge_desc, produces=None, needs=None,
                 step=0, writes='', rate=0.0, unit='', est=0.0, check=False):
        self.key, self.title, self.tier, self.fn = key, title, tier, fn
        self.judge_desc, self.produces, self.needs = judge_desc, produces or [], needs or []
        self.step, self.writes = step, writes
        # 这个阶段算缓存指纹时**要不要带上 `cfg=`**（§157）。默认带；
        # 只有"产出配置表本身"的 `cfg.*` 阶段要置 False ——
        # 它们的工作就是改写 inputs/gamecfg，被自己的产物判过期就成了永动机。
        self.produces_cfg = key.startswith('cfg.')
        # 预计耗时的两种来源，**只允许填量过的数**（没量过就留 0，界面会显示"未知"）：
        #   rate/unit —— 按本次范围线性估算（秒/单位），范围越大越久的那类阶段
        #   est       —— 与范围基本无关的固定耗时（实测秒数）
        self.rate, self.unit, self.est = rate, unit, est
        # check=True ⇒ 这一步是**验收**，不是生产：结果一律不缓存
        self.check = check

    @property
    def live(self):
        return self.tier == 'live'

    def eta(self, n):
        """→ (秒, 说明) 或 (None, 为什么未知)。"""
        if self.rate and n:
            return self.rate * n, f'按实测 {self.rate:g} 秒/{self.unit} × {n} {self.unit}'
        if self.est:
            return self.est, f'实测约 {self.est:g} 秒'
        return None, '这一步没量过，不猜'



# 阶段属于哪一步、写到哪里，是**流水线自身的事实**，所以定义在这里而不是面板里：
# 面板曾经打算自己抄一份分组表，抄了就会有「加了新阶段、界面把它藏起来」这种漂移。
# step=0 的阶段会被界面显式标成「未归组」并判红，不静默丢弃。
STEPS = {
    1: ('接模拟器', '只读比对设备包 · 拉包需签字'),
    2: ('同步配置表', '解 sharecfg 与 scripts · 重发布权威元数据（写 inputs/ 需签字）'),
    3: ('重新导出', '源包重算 · 默认进暂存区'),
    4: ('看图对比', '出改前|改后总表 · 不写正式区'),
    5: ('签字换入', '暂存区 → Output/ · 重建索引 + 回归'),
}


# 临时总闸：旧范围只按包数盖章，不可用于本轮更新。
# 不接受环境变量或命令行绕过；须待安全计划、备份及验收链落地再移除。
SAFE_UPDATE_SCOPE_READY = False
RESULTS = {}


def update_request_allowed(want, *, full=False):
    return SAFE_UPDATE_SCOPE_READY or (not full and bool(want) and set(want) <= {'preflight'})


def verdict(key, ok, detail):
    RESULTS[key] = {'ok': ok, 'detail': detail, 'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    log(f'  {"✅" if ok else "❌"} {key}: {detail}')
    return ok


# ---------------------------------------------------------- 0 配置表链（sharecfg → inputs/gamecfg）
# 2026-10-05 并入。此前台子只管「源包 → 产物」，把 `inputs/` 当成静态前提——
# 而它恰恰会随版本过期：`preflight` 的 sha256 只证明"文件跟上次发布它时一样"，
# **不证明"它跟游戏一样"**（2026-10-04 实测：包是 10-01 拉的、表还是 09-24 那份，
# 于是新自机的皮肤行/台词/CV 全查不到，label 回落 + 语音接不上，见 §82）。
CFG_DIR = os.path.join(ROOT, '.diag', 'sharecfg_re')
CFG_PUBLISH = [('tools/sharecfg_re/42_publish_gamecfg.py', '皮肤表 / 声优 / 台词 / 语音类别 / 舰船统计'),
               ('tools/sharecfg_re/45_publish_npc_painting.py', '秘书舰 NPC 立绘名'),
               ('tools/sharecfg_re/46_publish_name_code.py', '{namecode} 占位符展开表'),
               ('tools/sharecfg_re/47_publish_npc_voice.py', '秘书舰语音包号与台词正文'),
               ('tools/sharecfg_re/48_publish_meta_group_bridge.py',
                'META 补桥表（有船行、缺皮肤行的实体；立绘取剧情行的 prefab）')]


def cfg_src_newest():
    """配置链三个输入源（sharecfgdata 目录、scripts32/64 两个包）在盘上的最新 mtime。"""
    out = {}
    d = os.path.join(AB, 'sharecfgdata')
    if os.path.isdir(d):
        out['sharecfgdata'] = max([os.path.getmtime(os.path.join(d, f)) for f in os.listdir(d)] or [0])
    for nm in ('scripts32', 'scripts64'):
        p = os.path.join(AB, nm)
        if os.path.isfile(p):
            out[nm] = os.path.getmtime(p)
    return out


def cfg_published_at():
    """`inputs/gamecfg` 上次发布的日期（台账 `landed_at`），取不到返回 ''。"""
    led = os.path.join(ROOT, 'inputs', 'gamecfg', 'MANIFEST.json')
    try:
        return str(json.load(open(led, encoding='utf-8'))['provenance'].get('landed_at') or '')
    except Exception:
        return ''


def cfg_fresh():
    """→ (源最新日期, 发布日, 源是否新于发布)。这是"这次到底有没有新配置可取"的唯一口径。"""
    src = cfg_src_newest()
    if not src:
        return '', '', False
    newest = max(src.values())
    import datetime as _dt
    sd = _dt.date.fromtimestamp(newest).isoformat()
    pub = cfg_published_at()
    return sd, pub, (not pub) or sd > pub


def st_cfg_decrypt(full, approved):
    """34 号：解 `scripts32/64`（www() 按块号 %4 的四种模式）。判据用它自带的已知明文比对。

    ⚠️ 这一步是整条链上**唯一可能因游戏大版本跳变而判红**的地方（密钥/模式排布换了）。
    红了要停下来给人看，不许把"猜出来的明文"写进下游。
    """
    sd, pub, stale = cfg_fresh()
    rc, so, se = run([PY, 'tools/sharecfg_re/34_www_four_modes.py'], timeout=3600,
                     echo=['UnityPy 打开成功', '排列', '失败', '❌'])
    txt = (so or '') + (se or '')
    # 判据必须**逐文件**看：34 是"一个文件一段"地验的，只看"输出里出现过成功"会被
    # 另一个文件的成功骗过去（实测 scripts64 的 .full.ab 打不开、scripts32 成功 ⇒ 判绿）。
    secs = {}
    for chunk in txt.split('\n== ')[1:]:
        secs[chunk.split()[0].strip()] = chunk
    src = cfg_src_newest()
    done, bad = [], []
    for nm in ('scripts64', 'scripts32'):
        ab = os.path.join(CFG_DIR, nm + '.full.ab')
        if not os.path.isfile(ab):
            continue                       # 这个包本来就不在盘上，不算失败
        done.append(nm)
        if 'UnityPy 打开成功' not in secs.get(nm, ''):
            bad.append(f'{nm} 的 UnityPy 复验未过')
        elif os.path.getmtime(ab) < (src.get(nm, 0) - 2):
            bad.append(f'{nm} 的产物比输入包旧（本次没真解它）')
    if not done:
        return verdict('cfg.decrypt', False, f'盘上没有 scripts32/64 任一源包（rc={rc}）'
                                             f' ⇒ 先跑 pull 把配置包拉下来')
    ok = rc == 0 and not bad
    sd, pub, stale = cfg_fresh()
    return verdict('cfg.decrypt', ok,
                   f'逐文件复验 {len(done)} 个（{"、".join(done)}）：'
                   + ('全过' if ok else '红: ' + '; '.join(bad))
                   + (f' | 源 {sd} 比发布日 {pub} 新 ⇒ 这次确实有新配置'
                      if stale else f' | 源 {sd} 不比发布日 {pub} 新（这次更新没带新配置）'))


def st_cfg_lua(full, approved):
    """35 + 41：从解开的 scripts 里导 774 张 lua 表 → `.diag/sharecfg_re/lua_json/`。"""
    rc, so, _ = run([PY, 'tools/sharecfg_re/35_export_sharecfg_lua.py', '--limit', '0'],
                    timeout=3600, echo=['本次导出', '字节码', '容器'])
    if rc:
        return verdict('cfg.lua', False, f'35 号导出失败 rc={rc}')
    rc2, so2, _ = run([PY, 'tools/sharecfg_re/41_export_lua_tables.py', '--all', '--yes'],
                      timeout=3600, echo=['遍历', '桩', 'FAIL', '✗'])
    d = os.path.join(CFG_DIR, 'lua_json')
    n = len([f for f in os.listdir(d) if f.endswith('.json')]) if os.path.isdir(d) else 0
    newest = max([os.path.getmtime(os.path.join(d, f)) for f in os.listdir(d)] or [0]) \
        if os.path.isdir(d) else 0
    ok = rc2 == 0 and n >= 700 and newest >= (max(cfg_src_newest().values() or [0]) - 2)
    return verdict('cfg.lua', ok, f'lua_json {n} 张（基线 772）· 41 号 rc={rc2}'
                                  f'· 落盘比源包新 {"是" if newest and ok else "否"}'
                                  + ('' if n >= 700 else ' ⇒ 表数掉了，多半是容器结构变了，要人看'))


def st_cfg_disk(full, approved):
    """37 号：解析盘上 `sharecfgdata/`（32 张表）→ cfg_json / cfg_json_scalar，并报**行数差分**。

    差分写进 `.diag/pipeline/cfg_delta.json`，供 `meta` 档的权威闸门当期望值——
    否则那条闸门的"条目集合增删必须为 0"会**天生拒绝新角色**（新自机一加行就判红）。

    ⚠️ **两个模式都必须跑，它们写不同的目录，而下游各读一个**：
      · `--all`        → `.diag/sharecfg_re/cfg_json/`（42 号发布 `ship_skin_words` 读它）
      · `--scalar-all` → `.diag/sharecfg_re/cfg_json_scalar/`（42 号发布
        **`ship_skin_template` 皮肤表读它** —— `scripts/skin_table.py` 的 DEV_FILE 源头）
    2026-10-17 实测：只跑 `--all` 时 `cfg_json_scalar` 静静停在 09-25，发布出去的皮肤表
    因此少 6 行（含 `aerjiliya_4`「严厉女仆不严厉」）⇒ 新皮肤没名字、`_3` 档语音一条都解不出来，
    而差分拿"旧的 scalar"比"旧的已发布"得出"新增 0 行"的假绿灯。见 docs/TROUBLESHOOTING.md §155。
    """
    t0 = time.time()
    rc, so, se = run([PY, 'tools/sharecfg_re/37_parse_sharecfgdata.py', '--all', '--yes'],
                     timeout=3600, echo=['帧覆盖', '残差', '✗', '失败'])
    rc2, so2, se2 = run([PY, 'tools/sharecfg_re/37_parse_sharecfgdata.py', '--scalar-all', '--yes'],
                        timeout=3600, echo=['记录', '词表', '含中文行'])
    sc = os.path.join(CFG_DIR, 'cfg_json_scalar')
    dev = os.path.join(sc, 'ship_skin_template.json')
    if rc or rc2 or not os.path.isfile(dev):
        return verdict('cfg.disk', False,
                       f'37 号解析失败（--all rc={rc} / --scalar-all rc={rc2}）'
                       f'或没产出 ship_skin_template.json')
    # 新鲜度闸：发布会读的那个文件必须是**这一轮**写的。旧文件比 t0 还早 = 没刷新，
    # 此时若放行，发布就是把过期皮肤表重新抄一遍（症状：新皮肤无名、无语音映射）。
    if os.path.getmtime(dev) < t0:
        return verdict('cfg.disk', False,
                       f'cfg_json_scalar/ship_skin_template.json 还是 '
                       f'{time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(dev)))} 的'
                       f'（本轮开始于 {time.strftime("%H:%M", time.localtime(t0))}）'
                       f' ⇒ --scalar-all 没写进去，发布会拿旧表，拒')
    try:
        new_rows = json.load(open(dev, encoding='utf-8'))
    except Exception as e:
        return verdict('cfg.disk', False, f'新皮肤表读不出来：{type(e).__name__} {str(e)[:80]}')
    # 内容健全性闸：帧模型解歪时"记录数/残差"照样好看（2026-10-17 实测 2871 条、残差 0、
    # 含中文值 0、字段全是 ship_data 的 smoke/torpedo）⇒ 只认"像皮肤表"的结果。
    probe = [r for r in list(new_rows.values())[:200] if isinstance(r, dict)]
    has_painting = any('painting' in r for r in probe)
    has_cjk = any(isinstance(v, str) and any('一' <= c <= '鿿' for c in v)
                  for r in probe for v in r.values())
    if not probe or not has_painting or not has_cjk:
        return verdict('cfg.disk', False,
                       f'解析结果不像皮肤表（{len(new_rows)} 行，painting={has_painting}，'
                       f'中文={has_cjk}） ⇒ 容器格式可能变了，别拿它发布，先看 37 号')
    pub_p = os.path.join(ROOT, 'inputs', 'gamecfg', 'ship_skin_template.json')
    old_rows = json.load(open(pub_p, encoding='utf-8')) if os.path.isfile(pub_p) else {}
    added = sorted(set(map(str, new_rows)) - set(map(str, old_rows)))
    lost = sorted(set(map(str, old_rows)) - set(map(str, new_rows)))
    delta = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'rows_new': len(new_rows),
             'rows_pub': len(old_rows), 'added': len(added), 'lost': len(lost),
             'added_sample': added[:12]}
    os.makedirs(WORK, exist_ok=True)
    json.dump(delta, open(os.path.join(WORK, 'cfg_delta.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    n_tab = len([f for f in os.listdir(sc) if f.endswith('.json')]) if os.path.isdir(sc) else 0
    ok = n_tab >= 30 and not lost
    return verdict('cfg.disk', ok,
                   f'磁盘侧 {n_tab} 张表（期望 32）· 皮肤行 {delta["rows_pub"]} → {delta["rows_new"]}'
                   f'，**新增 {delta["added"]} 行**{("：" + ", ".join(added[:6])) if added else ""}'
                   + (f'｜**丢掉 {len(lost)} 行**（{", ".join(lost[:4])}）——解析或发布漏了，拒'
                      if lost else '')
                   + (' ⇒ 发布后 meta 才会给这些皮肤起名、语音档位才解得出来' if added
                      else ' ⇒ 这次更新没带新皮肤'))


def st_cfg_publish(approved):
    """42/45/46/47/48：把解出来的表发布成 `inputs/gamecfg/*.json` + 台账。**live 档**（写权威输入）。

    未签字时只跑各脚本的 `--check`（只读断言），签字后才真写盘——`inputs/` 是整条线的
    唯一起点，写坏了下游全部跟着错，所以这一档的确认权必须留在人那里。

    ⚠️ 发布前先查**解析产物的新鲜度**：42 号读的皮肤表来自
    `.diag/sharecfg_re/cfg_json_scalar/ship_skin_template.json`，它必须比源包
    `sharecfgdata/ship_skin_template` 新。2026-10-17 实测：只跑 `--all` 不跑 `--scalar-all`
    时这个文件停在 09-25，发布只是把过期表重新抄一遍，`--check` 全绿也发现不了（§155）。
    `cfg.disk` 又是 staged 档、会被"同指纹已完成"缓存跳过 ⇒ 这一道闸必须长在发布档上。
    """
    mode = 'publish' if 'cfg.publish' in approved else 'check'
    src = os.path.join(ROOT, 'files', 'AssetBundles', 'sharecfgdata', 'ship_skin_template')
    dev = os.path.join(CFG_DIR, 'cfg_json_scalar', 'ship_skin_template.json')
    if not os.path.isfile(dev):
        return verdict('cfg.publish', False,
                       f'没有解析产物 {os.path.relpath(dev, ROOT)} ⇒ 先跑 cfg.disk，'
                       f'否则发布的是 inputs/ 里的旧表')
    if os.path.isfile(src) and os.path.getmtime(dev) < os.path.getmtime(src):
        return verdict('cfg.publish', False,
                       '皮肤表解析产物比源包旧（%s < %s） ⇒ 先重跑 cfg.disk'
                       '（勾上「缓存：已绕过」，它现在会同时跑 --scalar-all），'
                       '否则这一发布只是把过期表重新抄一遍'
                       % (time.strftime('%m-%d %H:%M', time.localtime(os.path.getmtime(dev))),
                          time.strftime('%m-%d %H:%M', time.localtime(os.path.getmtime(src)))))
    bad = []
    for script, what in CFG_PUBLISH:
        cmd = [PY, script] + ([] if mode == 'publish' else ['--check'])
        rc, so, se = run(cmd, timeout=1800, echo=['闸门', '绿', '红', '✗', 'WRITE'])
        tail = ((so or '') + (se or '')).strip().splitlines()
        print('  %s %-14s %s' % ('✅' if rc == 0 else '❌', os.path.basename(script)[:12],
                                 (tail[-1][:78] if tail else f'rc={rc}')))
        if rc:
            bad.append(f'{os.path.basename(script)}(rc={rc})')
    rc2, so2, _ = run([PY, 'scripts/diag/check_inputs.py', 'gamecfg'], timeout=300,
                      echo=['PASS', 'FAIL', '漂移'])
    if mode == 'check':
        return verdict('cfg.publish', not bad,
                       f'未签字 ⇒ 只跑 5 个发布脚本的 --check（只读断言）：'
                       f'{"全过" if not bad else "红: " + "; ".join(bad)}'
                       f' ⇒ 看过差分再 --approve cfg.publish')
    return verdict('cfg.publish', (not bad) and rc2 == 0,
                   f'已发布 5 张表；台账校验 check_inputs {"绿" if rc2 == 0 else "红"}'
                   + (f'：{(so2 or "").strip().splitlines()[-1][:70]}' if rc2 else '')
                   + (f'｜红项 {"; ".join(bad)}' if bad else ''))


# ---------------------------------------------------------- 1 preflight
def st_preflight_readonly():
    """只报告预检结论，不重判或重写旧阶段缓存。"""
    saved = dict(RESULTS)
    try:
        RESULTS.clear()
        st_preflight()
        return 0 if RESULTS.get('preflight', {}).get('ok') else 1
    finally:
        RESULTS.clear()
        RESULTS.update(saved)


def st_preflight():
    bad = []
    for led in ('azdata', 'gamecfg'):
        rc, so, se = run([PY, 'scripts/diag/check_inputs.py', led])
        log(f'  权威输入台账 {led}: {"PASS" if rc == 0 else "FAIL"}')
        if rc:
            bad.append(f'{led}({(so or se).strip().splitlines()[-1][:70] if (so or se).strip() else "rc"}={rc})')
    # **新鲜度**：台账 sha256 只证明"文件跟上次发布时一样"，不证明"它跟游戏一样"。
    # 源包比发布日新 ⇒ 配置链必须重跑，否则 meta 档会拿旧表重刷一遍（§82 那个失效模式）。
    sd, pub, stale = cfg_fresh()
    log(f'  配置表新鲜度: 盘上配置源最新 {sd or "?"} / inputs/gamecfg 发布 {pub or "?"}'
        f' ⇒ {"⚠️ 源比表新，先跑 cfg 四档" if stale else "表不比源旧"}')
    if stale:
        bad.append(f'配置表过期（源 {sd} > 发布 {pub}）⇒ 跑 cfg.decrypt/cfg.lua/cfg.disk/cfg.publish')
    rc, so, _ = run([PY, 'scripts/fetch_gallery_vendor.py', '--check'])
    log(f'  vendor 台账: {"PASS" if rc == 0 else "FAIL"}')
    if rc:
        bad.append('vendor')
    # 依赖表与权威元数据在不在（后面好几个阶段要吃它）
    for f in ('dependency_manifest.json', 'ship_meta.json'):
        if not os.path.isfile(os.path.join(OUT, f)):
            bad.append(f'缺 {f}')
    return verdict('preflight', not bad, '权威输入与 vendor 全绿' if not bad else '红: ' + '; '.join(bad))


# ---------------------------------------------------------- 2 pull（读档 + 可选换入）
def write_scope(paths, new, changed):
    """把"哪些源包变了"落成交付清单，并当场盖上**当前**输入指纹。

    两份文件必须一起写、一次写 —— 上一版只写了 affected.meta、从没写过 affected.txt，
    于是读侧永远拿到"没有清单"，而下游把那理解成全量（见 scope_state 的注释）。

    ⚠️ **空清单不得覆盖非空清单**。2026-10-01 15:53 用户那次运行就是这么把 1154 条真范围
    冲成 0 条的：包已经拉完 ⇒ diff 报 0 变更，同时依赖表刚换入 ⇒ 整条指纹变了 ⇒ 旧清单被判过期
    ⇒ 走进"写空"分支。之后所有导出阶段都以为"增量里没有东西"，14 张新立绘静默消失。
    现在：旧的先留 `affected.prev.txt`，空结果一律沿用旧清单，只重盖指纹戳。
    """
    os.makedirs(WORK, exist_ok=True)
    ps = sorted(set(x.strip() for x in paths if x.strip()))
    cur = os.path.join(WORK, 'affected.txt')
    had = [x.strip() for x in open(cur, encoding='utf-8') if x.strip()] if os.path.isfile(cur) else []
    kept = False
    if not ps and had:
        ps, kept = had, True
    elif had and had != ps:
        shutil.copy2(cur, os.path.join(WORK, 'affected.prev.txt'))
    with open(cur, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(ps) + ('\n' if ps else ''))
    with open(os.path.join(WORK, 'affected.meta'), 'w', encoding='utf-8') as f:
        json.dump({'fingerprint': fingerprint(),          # 拉完包要重算：bundles= 变了
                   'at': time.strftime('%Y-%m-%d %H:%M:%S'),
                   'paths': len(ps), 'new': new, 'changed': changed,
                   'kept_from_prev': kept}, f, ensure_ascii=False)
    return len(ps)



def st_pull(approved):
    # 旧批准只表示同意覆盖，不绑定已核验的目标、设备与备份。
    # 新计划/备份链验收前，不得启动旧式拉包，亦不许把旧范围伪装成本次签字。
    if 'pull' in approved:
        return verdict('pull', False, '旧版拉包缺少已绑定的安全计划和备份，暂不允许签字写入；'
                                     '未读取设备或修改资产。')
    os.makedirs(WORK, exist_ok=True)
    lst = os.path.join(WORK, 'diff_paths.txt')
    rc, so, se = run([PY, 'scripts/mumu_sync.py', 'diff', '--list-out', lst],
                     timeout=1800, echo=['新增', '大小不一致', '本地独有', '合计', '写出'])
    if rc != 0:
        # 安全闸被触发不等同于设备离线：旧清单不能作为本轮完成证据，
        # 更不能因为 scope_state('ok') 就把不完整检测伪装成绿灯。
        if 'E_UNSAFE_DETECT' in (so + se):
            return verdict('pull', False, '旧版差异检测不完整，安全同步尚未接入；'
                                         '未生成本轮清单，未连接设备或拉包。')
        # 失败原因优先取 stderr 的最后一行（traceback 的真正错误在那里），
        # 别拿 stdout 的进度行「读取模拟器文件列表…」当原因。
        err_lines = [x.strip() for x in se.splitlines() if x.strip()]
        out_lines = [x.strip() for x in so.splitlines() if x.strip()]
        why = (err_lines[-1] if err_lines else (out_lines[-1] if out_lines else f'rc={rc}'))[:160]
        # 老范围只按包数量盖章，同尺寸覆盖/外部变更可能让它看似有效。
        # 在可验证计划接入之前，任何扫描失败都不得靠旧范围续跑冒充本轮通过。
        return verdict('pull', False, f'差异检查失败：{why}；本轮设备未核实，'
                                      '旧范围不作为本次更新的通过依据。')
    txt = so + se
    m_new = re.search(r'新增[^\d]*(\d+)', txt)
    m_dir = re.search(r'大小不一致[^\d]*(\d+)', txt)
    new = int(m_new.group(1)) if m_new else -1
    diff_n = int(m_dir.group(1)) if m_dir else -1
    log(f'  diff: 新增 {new} / 大小不一致 {diff_n}')
    open(os.path.join(WORK, 'sync_diff.txt'), 'w', encoding='utf-8').write(txt)
    paths = [x for x in open(lst, encoding='utf-8')] if os.path.isfile(lst) else []
    if not paths:
        # **0 变更是合法状态，不是错误**：本地已经和设备一致（典型场景就是刚拉完包再点一次检查）。
        # 上一版把它判红 ⇒ 整条线钉死在第 1 步，而且第 1 步刚才是绿的（diff rc=0），红得毫无道理。
        mode, payload = scope_state(False)
        n_stem = len(affected_stems(False) or [])
        if mode == 'ok' and n_stem:
            return verdict('pull', True,
                           f'设备与本地一致（新增 0/变更 0）· 沿用上次 detect 的范围清单：'
                           f'{len(payload)} 个源包 → {n_stem} 个皮肤 stem')
        write_scope([], 0, 0)          # 非空的旧清单不会被它冲掉，见 write_scope 的注释
        return verdict('pull', True, '设备与本地完全一致（新增 0/变更 0）⇒ 本轮没有要重算的东西；'
                                     '要整库重算请命令行 --full')
    n_scope = write_scope(paths, new, diff_n)
    np_ = len(affected_stems(False) or [])
    if 'pull' not in approved:
        return verdict('pull', True, f'只读到 diff（新增 {new}/变更 {diff_n}）'
                                     f'· 范围清单 {n_scope} 个源包 → {np_} 个皮肤 stem 已落盘'
                                     f'· 未签字，请 --approve pull')
    rc, so2, _ = run([PY, 'scripts/mumu_sync.py', 'sync', '--apply'], timeout=7200,
                     echo=['完成', '失败', '合计', '进度'])
    if rc == 0:
        # 拉完包之后 bundles= 变了 ⇒ 同一份范围清单要重盖指纹，否则下一次跑会把它判成"过期"
        write_scope(paths, new, diff_n)
    return verdict('pull', rc == 0, f'sync --apply rc={rc}'
                                    + (f'· 范围清单已按新指纹重盖（{np_} 个皮肤 stem）' if rc == 0 else ''))



# ---------------------------------------------------------- 3 deps
# 本管线**真正消费**依赖表的目录。判"丢了要不要命"只能按这个来：
# 整表要求"一条都不能少"看着严格，实际会把游戏自己删掉的 4 个 iconframe 条目
# 变成一条永远过不去的红（2026-10-01 首次真跑就撞上），而它跟我们的产物毫无关系。
CONSUMED_TOPS = ('painting', 'paintingface', 'spinepainting', 'live2d', 'cue', 'dependencies')


def deps_classify(old, new):
    """新表 vs 旧表 → (fatal, benign)：丢了**消费范围内**的条目才叫回退。"""
    def tops(k, rec):
        f = str((rec or {}).get('file', '')).replace('\\', '/')
        parts = [x for x in (k.split('/') + f.split('/')) if x and x != '..']
        return {p for p in parts if p in CONSUMED_TOPS}

    fatal, benign = [], []
    for k in old:
        if k not in new:
            (fatal if tops(k, old[k]) else benign).append(k)
    return fatal, benign


def st_deps(approved):
    """重生成官方依赖表。WF-15 第 3 步：最容易漏的一步，漏了新包 PPtr 解析不到。"""
    tmp = os.path.join(WORK, 'dependency_manifest.json')
    rc, _, _ = run([PY, 'scripts/export_dependency_manifest.py', '--out', tmp], timeout=3600)
    if rc or not os.path.isfile(tmp):
        return verdict('deps', False, f'重生成失败 rc={rc}')
    old = json.load(open(os.path.join(OUT, 'dependency_manifest.json'), encoding='utf-8')) \
        if os.path.isfile(os.path.join(OUT, 'dependency_manifest.json')) else {}
    new = json.load(open(tmp, encoding='utf-8'))
    fatal, benign = deps_classify(old, new)
    lost = fatal + benign
    log(f'  依赖表 旧 {len(old)} 条 → 新 {len(new)} 条，丢失 {len(lost)} 条'
        f'（其中本管线消费的 {len(fatal)} 条、不消费的 {len(benign)} 条）')
    if fatal:
        sample = '; '.join(f'{k}→{(old[k] or {}).get("file", "?")}' for k in fatal[:6])
        return verdict('deps', False, f'新表丢了 {len(fatal)} 个**本管线要消费的**旧包，拒绝换入。'
                                      f'丢了这些（最多列 6 个）：{sample}'
                                      f' ⇒ 先确认是本地源包被误删（那要先补包）还是游戏真删了')
    if benign:
        log(f'  · 忽略的丢失条目（本管线不消费）：{", ".join(benign[:6])}'
            + ('…' if len(benign) > 6 else ''))
    if not ('deps' in approved):
        return verdict('deps', True, f'新表已就绪（+{len(new) - len(old)} 条）在临时区'
                                     f'· 未签字，请 --approve deps')
    shutil.copy2(os.path.join(OUT, 'dependency_manifest.json'),
                 os.path.join(WORK, 'dependency_manifest.prev.json'))
    shutil.copy2(tmp, os.path.join(OUT, 'dependency_manifest.json'))
    return verdict('deps', True, f'已换入 Output/（旧表留在 {WORK}/dependency_manifest.prev.json）')


# ---------------------------------------------------------- 4 meta
def st_meta(approved):
    # ═══ 2026-12-08 补：**本轮任何改动之前**先留一份 ship_meta 权威快照 ═══
    # ## 为什么必须在这里（审核指出第 1 项修法未生效）
    # 上一版在 `st_derive` 里做 `copy(OUT/ship_meta.json → WORK/index.prev.meta.json)`，
    # 但 `st_meta`（step=3）在 derive（step=5）**之前**就把新 meta 换入 Output
    # ⇒ 复制到的是**新**版 ⇒ `--meta-old` 与 `--meta-new` 同源 ⇒ `mo == mn`
    # ⇒ `meta_blessed_ship` 的 `ov != nv` 恒假 ⇒ 判据仍等于没写。
    # 不签字路径更糟：Output 保持旧版 ⇒ mo=mn=旧版，同样恒假。
    # ⇒ 快照必须落在**第一次可能改动 Output/ship_meta.json 之前**，且无条件执行。
    _prev_meta = os.path.join(WORK, 'index.prev.meta.json')
    _live_meta = os.path.join(OUT, 'ship_meta.json')
    if os.path.isfile(_live_meta) and not os.path.isfile(_prev_meta):
        try:
            shutil.copy2(_live_meta, _prev_meta)
            log(f'  ship_meta 改前快照 → {_prev_meta}（供 derive 的索引闸门做同源核对）')
        except Exception as e:
            log(f'  ⚠️ ship_meta 快照失败（{e}）⇒ 闸门的「随元数据变化」判据将不生效')
    rc, so, se = run([PY, 'scripts/build_ship_meta.py', '--work', WORK],
                     timeout=1800, echo=['条目', '无源', 'source'])
    if rc:
        return verdict('meta', False, f'--diag 失败 rc={rc}')
    tmpdir = os.path.join(WORK, 'meta')
    os.makedirs(tmpdir, exist_ok=True)
    rc, so, _ = run([PY, 'scripts/build_ship_meta.py', '--write', '--out', tmpdir, '--work', WORK],
                    timeout=1800, echo=['写入', '条目'])
    if rc or not os.path.isfile(os.path.join(tmpdir, 'ship_meta.json')):
        return verdict('meta', False, f'--write --out 失败 rc={rc}')
    if not ('meta' in approved):
        return verdict('meta', True, '新 ship_meta 已产到临时区'
                                     '· 未签字，请 --approve meta')
    # 期望新增数取自 `cfg.disk` 报的差分；但换入前的新皮肤在临时区，变体文件数通常大于
    # 皮肤行数（36 文件 / 16 行），所以再用「临时区新 stem」抬一次下界。
    delta = 0
    dp = os.path.join(WORK, 'cfg_delta.json')
    if os.path.isfile(dp):
        try:
            delta = int(json.load(open(dp, encoding='utf-8')).get('added') or 0)
        except Exception:
            delta = 0
    live = {os.path.splitext(os.path.basename(p))[0]
            for p in glob.glob(os.path.join(OUT, 'Paintings_v2', '*.png'))}
    stage = {os.path.splitext(os.path.basename(p))[0]
             for p in glob.glob(os.path.join(WORK, 'Paintings_v2', '*.png'))}
    new_stems = len(stage - live)
    # 补记口径（2026-12-02）：cfg_delta 只统计**本轮**皮肤表新增行；如果上一轮立绘已经换入
    # 正式区、但 meta 因闸门红没换入，这批立绘在本轮就是"旧"的 ⇒ delta=0 且 new_stems=0，
    # 可重建出的 meta 仍比旧 meta 多一批条目，闸门会永远红、永远追不上。
    # 解法：新增条目里凡 `base_painting` 能在正式区/临时区找到立绘的，按「历史补记」放行；
    # 找不到立绘的新条目一律不抬上限 —— 这条不能变成凭空造条目的白名单。
    catchup = []
    try:
        old_mp = os.path.join(OUT, 'ship_meta.json')
        old_meta = json.load(open(old_mp, encoding='utf-8')) if os.path.isfile(old_mp) else {}
        new_meta = json.load(open(os.path.join(tmpdir, 'ship_meta.json'), encoding='utf-8'))
        paintings = {s.lower() for s in live | stage}
        catchup = [k for k in new_meta if k not in old_meta
                   and str(new_meta[k].get('base_painting') or '').strip().lower() in paintings]
    except Exception:
        pass                      # 读不出来就不放水，让闸门自己红
    expect_added = max(delta, new_stems, len(catchup))
    # ⚠️ 闸门必须在**换入之前**跑：old = 当前正式区 ship_meta，new = 带 --work 的重算。
    #    旧版先 copy 到正式区再跑，等于拿新文件跟它自己比 —— 临时区新增的皮肤永远漏检。
    rc2, so2, _ = run([PY, 'scripts/diag/ship_meta_authority_diff.py',
                       '--expect-added', str(expect_added), '--work', WORK],
                      echo=['闸门', '改动'])
    if rc2 != 0:
        return verdict('meta', False,
                       f'权威闸门红，未换入（期望新增 ≤{expect_added}）：'
                       + ((so2.strip().splitlines() or ['?'])[-1][:120]))
    bak = os.path.join(WORK, 'ship_meta.prev.json')
    if os.path.isfile(os.path.join(OUT, 'ship_meta.json')):
        shutil.copy2(os.path.join(OUT, 'ship_meta.json'), bak)
    shutil.copy2(os.path.join(tmpdir, 'ship_meta.json'), os.path.join(OUT, 'ship_meta.json'))
    return verdict('meta', True,
                   f'已换入并跑权威闸门 ship_meta_authority_diff → 绿（期望新增 ≤{expect_added}，'
                   f'临时区新增 {new_stems} 个 stem · 历史补记 {len(catchup)} 条）'
                   + (f'：{(so2.strip().splitlines() or ["?"])[-1][:80]}' if so2.strip() else ''))


# ---------------------------------------------------------- 5 导出类（全部 staged 到临时区）
# 部件/纹理/投影/表情差分包不是"一张立绘"，口径与 run_v2_full.is_main 保持一致
PART_SUFFIX = ('_rw', '_bj', '_front', '_jz', '_bg', '_shadow', '_shophx', '_mat')


def is_main_painting(fn):
    if fn.endswith('_tex') or fn.endswith('_res'):
        return False
    if '_dark_shadow' in fn or '_face' in fn:
        return False
    if fn == 'mat' or fn.startswith('mat_'):
        return False
    return not any(fn.endswith(s) for s in PART_SUFFIX)


def bundles_of(fp):
    """从输入指纹里取出**源包状态**那半（`bundles=92679`）。

    范围清单的新鲜度只能看这一半。原因（2026-10-01 真跑撞出来的）：正常顺序是
    「拉包 → 换入依赖表 → 跑导出」，而 `deps=` 那半会在换入依赖表的那一刻变掉
    ⇒ 拿整条指纹判过期，等于**每次正常运行都把刚写好的范围清单打成废纸**，
    于是所有导出阶段看到"增量里没有东西"，静默跳过 —— 14 张新立绘就这么没了。
    """
    return (fp or '').split(' ')[0]


def scope_stamp():
    """当前范围清单的身份（内容哈希）。清单换了 = 上一批"跳过/无事可做"的结论一律作废。

    只比输入指纹不够：2026-10-01 实测，清单被冲空之后跑出来的 `paintings: 本次增量没有立绘源包
    ⇒ 跳过` 也记在**同一个输入指纹**下；清单复原之后，界面照搬那条结论就还是绿的。
    """
    if not SAFE_UPDATE_SCOPE_READY:
        # 不与任何旧范围摘要相同，阻止重新启动的面板把旧结果显示为当前绿灯。
        return 'unverified-scope-blocked'
    p = os.path.join(WORK, 'affected.txt')
    try:
        return hashlib.md5(open(p, 'rb').read()).hexdigest()[:10]
    except OSError:
        return 'none'


def scope_state(full, fp=None):
    """当前范围状态；SAFE_UPDATE_SCOPE_READY 关闭时旧范围始终不可用。

      'full'    —— 显式 --full，payload=None
      'ok'      —— payload = 变更源包的相对路径清单（`AssetBundles/<top>/<file>`）
      'missing' —— 从没跑过 detect（或清单没有配套的指纹戳）
      'stale'   —— 清单属于**另一批源包**（只比 `bundles=`，见 `bundles_of` 的注释）

    ⚠️ 这里**绝不把 missing/stale 当成"全量"**。上一版就是这个问题：`affected.txt` 从来
    没有人生成（st_pull 只写了 affected.meta），这个函数一路返回 None，而 None 在下游的
    含义恰好是"全量" ⇒ 所谓增量静默变成全库重跑，`--plan` 还印着"增量：尚未 detect"
    让人以为范围是收窄的。宁可判红停下，也不许偷偷扩大写入面。

    `fp` 让调用方把**已经算好的**输入指纹传进来：算一次要 walk 9 万多个源包，面板一次
    `/api/state` 里以前各处各算 4~6 遍，实测那一拍 5.8 秒 ⇒ 前端轮询超时，看着就是进度不动。
    """
    if not SAFE_UPDATE_SCOPE_READY:
        return 'stale', '旧大小范围仅作历史保留；安全计划/备份尚未接入。'
    if full:
        return 'full', None
    p = os.path.join(WORK, 'affected.txt')
    mp = os.path.join(WORK, 'affected.meta')
    if not os.path.isfile(p):
        # 只报文件名：别用 os.path.relpath(清单, ROOT)——WORK 落到别的盘符上会抛
        # ValueError: path is on mount 'C:', start on mount 'D:'
        return 'missing', '没有 affected.txt（第 1 步的 detect 还没跑过）'
    if not os.path.isfile(mp):
        return 'missing', 'affected.txt 没有配套的 affected.meta ⇒ 不知道它是哪次 detect 产的'
    try:
        meta = json.load(open(mp, encoding='utf-8'))
    except Exception as e:
        return 'missing', f'affected.meta 读不出来（{type(e).__name__}）'
    fp = fp or fingerprint()
    if bundles_of(meta.get('fingerprint')) != bundles_of(fp):
        return 'stale', (f'清单产于 {meta.get("at", "?")}，源包数 '
                         f'{bundles_of(meta.get("fingerprint"))} ≠ 当前 {bundles_of(fp)}')
    return 'ok', [x.strip() for x in open(p, encoding='utf-8') if x.strip()]


def stems_for(top, paths, main_only=False):
    """把路径清单映射成**某一个阶段**能吃的 stem 集合。

    ⚠️ 必须按阶段过滤：立绘脚本收到不属于自己目录的名字会打 ✗，而它的判据正是
    「✗ 行数为 0」⇒ 一份混合清单会让这一步每次判红、并把整条线停在它那里。

    ⚠️ "是不是主皮肤"最终由**磁盘上有没有那个不带后缀的包**裁判，不靠后缀表：
    `run_v2_full` 那份 PART_SUFFIX 漏掉了带编号的部件（实测 `a2_n_bj1_tex` 归并成
    `a2_n_bj1` 后躲过了 `_bj` 检查，而 painting/ 下并没有 `a2_n_bj1` 这个主包 ⇒ 渲染
    报 ✗ ⇒ 整条线判红停住）。后缀只能当快速预筛。
    """
    pre = 'AssetBundles/' + top + '/'
    d = os.path.join(AB, top)
    got = set()
    for rel in paths or []:
        r = rel.replace('\\', '/')
        if not r.startswith(pre):
            continue
        fn = r[len(pre):]
        if '/' in fn:                       # 再往下一层的不属于本阶段的枚举口径
            continue
        stem = fn[:-4] if fn.endswith(('_tex', '_res')) else fn
        if main_only and not is_main_painting(stem):
            continue
        if os.path.isdir(d) and not (os.path.isfile(os.path.join(d, stem))
                                     or os.path.isdir(os.path.join(d, stem))):
            continue                        # 磁盘上没有这个主包 ⇒ 不是本阶段的活
        got.add(stem)
    return sorted(got)



def affected_stems(full, fp=None):
    """**面板在读这个函数名**（pipeline_panel.scope_safe），别改名。

    返回本次增量涉及的 stem 列表（各阶段去重后的并集）；None = 范围不可用
    （显式 --full，或 detect 没跑 / 已过期）⇒ 面板显示"未算"。
    """
    mode, payload = scope_state(full, fp)
    if mode != 'ok':
        return None
    u = set(stems_for('painting', payload, main_only=True)) | set(stems_for('spinepainting', payload))
    return sorted(u)


def scope_or_stop(key, full, top, main_only=False):
    """导出阶段的统一入口：范围不可用时**判红并停下**，可用时返回 stem 列表。

    返回 (todo, None) 或 (None, 已落好的判红结论)。`todo=None` 表示 --full。
    """
    mode, payload = scope_state(full)
    if mode in ('missing', 'stale'):
        return None, verdict(key, False, f'增量范围不可用：{payload}'
                                        f' ⇒ 拒绝按全量兜底。先看第 1 步的 diff，'
                                        f'真要做全量请命令行 --full')
    if mode == 'full':
        return None, None
    return stems_for(top, payload, main_only=main_only), None


def stale_in(tgt, made, pat='*.png'):
    """临时区里属于**上一批**的产物数 —— review/换入会把它们一起算进去，必须说出口。"""
    n = count(tgt, pat)
    return max(0, n - made) if n > 0 and made is not None else 0




def st_paintings(full, approved):
    todo, stop = scope_or_stop('paintings', full, 'painting', main_only=True)
    if stop is not None:
        return stop
    tgt = os.path.join(WORK, 'Paintings_v2')
    if todo is not None and not todo:
        return verdict('paintings', True, '本次增量没有立绘源包 ⇒ 跳过（临时区未动）')
    os.makedirs(tgt, exist_ok=True)
    if todo is None:
        log('  --full：以 painting/ 源包枚举主皮肤（沿用 run_v2_full 的 is_main 口径）')
        sys.path.insert(0, HERE)
        import run_v2_full as rv
        todo = rv.baseline_targets()
        log(f'  主皮肤 {len(todo)} 个 stem')
    fail = 0
    why = []
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        rc, so, _ = run([PY, 'scripts/compose_paintings_v2.py'] + batch + ['--out', tgt,
                     # ═══ 2026-12-08 补：必须传 `--faces all` ═══
                     # ## 缺了什么
                     # 只传 `--out` ⇒ 每个皮肤**只出默认脸**，`<key>_faceN.png` 一张不出。
                     # ## 为什么这是缺陷
                     # 画廊的表情差分全靠 `_faceN.png`（脸贴片）+ `face_slots.json`（位置）。
                     # 管线不产 ⇒ 重跑 paintings 后已导出的 14276 张贴片变成孤儿，
                     # 而索引器的 `faces` 字段会整段消失。
                     # ## 已有产物哪来的
                     # 盘上 14276 张贴片来自**某次手工加了 `--faces all`** 的运行。
                     # 实测 `compose_paintings_v2.py --faces all` 产的就是脸贴片
                     # （449×501，不是整图），与盘上文件逐字节相同（feiteliekaer_4 6/6 相同）。
                     '--faces', 'all'],
                        timeout=3600, echo=['完成', '✗'])
        # ⚠️ 判据只认每批的收尾汇总行 `完成 N，失败 M`，**不数 `✗` 行**：
        # 上一版数的是 `l.startswith('✗')`，而"没有可绘制部件"那条打的是 `"  ✗ …"`（两个前导空格）
        # ⇒ 这种真失败一条都数不到；再叠上临时区里上一批留下的旧 png（n>0），阶段照样判绿。
        # 该脚本恒 exit 0，所以"没读到汇总行"只能按**这一批全失败**处理（不许默认通过）。
        m = re.search(r'完成\s*(\d+)，失败\s*(\d+)', so or '')
        if m:
            nf = int(m.group(2))
            fail += nf
            if nf:
                why.append(f'批{min(i + 50, len(todo))} 失败{nf}')
        else:
            fail += len(batch)
            why.append(f'批{min(i + 50, len(todo))} 缺汇总行（rc={rc}）')
        log(f'  批次进度 {min(i + 50, len(todo))}/{len(todo)} 失败累计 {fail}')
    n = count(tgt, '*.png')
    left = stale_in(tgt, len(todo))
    return verdict('paintings', n > 0 and fail == 0,
                   f'本次渲染 {len(todo)} 个 stem / 临时区共 {n} 张 / 渲染失败 {fail} 个'
                   + (f'（{"; ".join(why[:4])}）' if why else '')
                   + (f' · ⚠️ 临时区还留着上一批的 {left} 张，第 3 步对照与第 4 步换入会把它们一起算进去'
                      if left else '')
                   + '（该脚本恒 exit 0，判据是每批「完成N，失败M」汇总行；缺汇总行=该批不算过）')


def st_spine(full, approved):
    todo, stop = scope_or_stop('spine', full, 'spinepainting')
    if stop is not None:
        return stop
    tgt = os.path.join(WORK, 'Spine_v2')
    d = os.path.join(AB, 'spinepainting')
    allnames = sorted(f for f in os.listdir(d)
                      if os.path.isfile(os.path.join(d, f)) and not f.endswith('_res'))
    names = allnames if todo is None else [n for n in allnames if n in set(todo)]
    if todo is not None and not names:
        return verdict('spine', True, '本次增量没有 Spine 皮肤包 ⇒ 跳过（临时区未动）')
    os.makedirs(tgt, exist_ok=True)
    fail = []
    for i in range(0, len(names), 25):
        b = names[i:i + 25]
        rc, so, _ = run([PY, 'scripts/extract_spine_v2.py'] + b + ['--out', tgt],
                        timeout=3600, echo=['成功', '失败', '✗'])
        fail += [l.split(':')[0].lstrip('✗ ') for l in so.splitlines() if l.startswith('✗')]
        # extract_spine_v2 的 rc 只在"有皮肤没提出 / 拒绝覆写"时非 0（它已改成失败即非零，§111）。
        # 正常失败会同时打 ✗ 行、被上一行数到；这里补 rc 是为了"崩在打 ✗ 之前"那种形状
        # 也别被 stale 目录里的旧 parts.json 冒充通过。
        if rc:
            fail.append(f'批量{i // 25 + 1} rc={rc}')
        log(f'  批次进度 {min(i + 25, len(names))}/{len(names)} 失败累计 {len(fail)}')
    rc, so, _ = run([PY, 'scripts/extract_spine_v2.py', '--parts-only']
                    + names + ['--out', tgt], timeout=1800, echo=['成功', '失败'])
    nparts = count(tgt, '*/parts.json')
    left = stale_in(tgt, len(names), '*')
    return verdict('spine', len(fail) == 0 and nparts >= len(names) - 1,
                   f'本次 {len(names)} 个皮肤 / 临时区 {count(tgt, "*")} 个目录 / '
                   f'parts.json {nparts} 份 / 失败 {len(fail)} {fail[:5]}'
                   + (f' · ⚠️ 临时区还留着上一批的 {left} 个目录' if left else ''))



def st_live2d(full, approved):
    """reconstruct → extract_motions → fix_model3 → 三道闸门。写向一律 --out 临时区。

    ⚠️ 两个脚本的 `--out` 都不是可选的：**不带它默认写 `Output/Live2D` 正式区**
    （`extract_motions` 只对 `--all` 做了强制，`--name` 没做）⇒ 这里任何调用都必须带 --out。
    """
    tgt = os.path.join(WORK, 'Live2D')
    todo, stop = scope_or_stop('live2d', full, 'live2d')
    if stop is not None:
        return stop
    if todo is not None and not todo:
        return verdict('live2d', True, '本次增量没有 Live2D 包 ⇒ 跳过（临时区未动）')
    os.makedirs(tgt, exist_ok=True)
    # 动作导出配方必须**显式钉住并回读打印**：默认值虽然已是生产配方（2026-10-17 改），
    # 但这里再钉一次，防止以后有人改默认值让增量重跑悄悄产出 118 条曲线的 motion。
    ENV['L2D_MOTION_LINEAR'] = '1'
    ENV['L2D_MOTION_EMIT_CONST'] = '1'
    log('  live2d 动作配方: L2D_MOTION_LINEAR=1 + L2D_MOTION_EMIT_CONST=1（与盘上 269 模型一致）')
    summ = []
    if todo is None:
        run([PY, 'scripts/reconstruct_live2d.py', '--all', '--out', tgt],
            timeout=7200, echo=['完成', '失败', '进度'])
        _, so2, _ = run([PY, 'scripts/extract_motions.py', '--all', '--out', tgt],
                        timeout=7200, echo=['[SUMMARY]', '失败'])
        summ = re.findall(r'\[SUMMARY\] 模型 (\d+)/(\d+) 处理完', so2)
        want = 1
        last = summ[-1] if summ else None
        trunc = (not summ) or (last and last[0] != last[1])
    else:
        for i, m in enumerate(todo):
            run([PY, 'scripts/reconstruct_live2d.py', '--name', m, '--out', tgt],
                timeout=1800, echo=['完成', '失败'])
            _, so2, _ = run([PY, 'scripts/extract_motions.py', '--name', m, '--out', tgt],
                            timeout=1800, echo=['[SUMMARY]', '失败'])
            summ += re.findall(r'\[SUMMARY\] 模型 (\d+)/(\d+) 处理完', so2)
            log(f'  live2d 进度 {i + 1}/{len(todo)}：{m} 已收尾')
        want = len(todo)
        trunc = len(summ) < len(todo)
    if trunc:
        return verdict('live2d', False,
                       f'extract_motions 收尾行 {len(summ)}/{want} 个 ⇒ 判为未完成或被截断'
                       '（该脚本失败仍可能 exit 0，不能拿退出码当通过）')
    # fix_model3 只有 env 通道 —— 显式注入并**打出来**（设计第 2 条）
    os.environ['L2D_OUT_DIR'] = tgt
    ENV['L2D_OUT_DIR'] = tgt
    log(f'  ⚠️ fix_model3 无 argv 通道，注入 L2D_OUT_DIR={tgt}（env 在脱离进程下不可复现，故必须回读确认）')
    rc3, so3, _ = run([PY, 'scripts/fix_model3.py'], timeout=1800)

    # ---- 动作转场时长回写（2026-12-04 新增）----
    # 🔴 为什么必须有：`extract_motions.py` 把 Meta.FadeInTime/FadeOutTime 全局写死 0
    #    （官方 motion3 的"格式样子"），游戏真实转场时长在 Animator 的
    #    m_TransitionDuration，由 extract_anim_state 落到 anim_state.json[model].fades。
    #    **没人写回 motion3 ⇒ 全部动作硬切**，观感 = "动作衔接不丝滑"。
    # ⚠️ 该脚本的读取目录必须显式给 `--src`：只给 `--out` 时它按 in-place 语义
    #    读同一目录，而这里写的是临时区 tgt —— 不给 --src 会读到正式区旧产物、
    #    判定"无需修改"而空转（历史假绿，见 apply_motion_fades.py docstring）。
    # ⚠️ 依赖 anim_state.json 已存在；不存在时该脚本 --all 会因读不到文件报错，
    #    这里按"可选步骤"处理：失败只记日志，不算判红（它不改曲线，只改两个 Meta 字段）。
    #
    # ═══ 🔴 2026-12-09 审核发现的时序倒置，已修 ═══
    # ```
    # 原设计：extract_anim_state 挂在 l2d_configs（第 19 阶段）
    #         而 apply_motion_fades 在 live2d（第 11 阶段）
    # ⇒ live2d 读的是**上一轮**的 anim_state.json
    # ⇒ 本轮重建的新 fades 要等**下一轮** live2d 才被消费
    # ⇒ 症状从"全部硬切"变成"比游戏慢一版"
    # ⇒ 且 `if os.path.isfile(...)` 永远为 True，"文件不存在就跳过"的降级路径形同虚设
    # ```
    # 修法：在 apply_motion_fades 之前**先**重建 anim_state.json
    #
    # ═══ 🔴 2026-12-09 第五轮审核发现 H1：跨档位写正式区，已修 ═══
    # ```
    # 第四轮我把 extract_anim_state 移进 st_live2d（staged 档，只该写 .diag/pipeline/）
    # 但 extract_anim_state.py 的 --out 默认是 Output/gallery_v2/anim_state.json（正式区）
    # ⇒ 一个声称"只写临时区"的阶段，每次都会覆写正式区数据文件
    # ⇒ 绕过了 swap-in 换入闸门
    # 实测：单跑 --name ougen_8，正式区 anim_state.json 从 3,559,957 字节
    #       （264 模型）被覆写成 22,357 字节（1 模型）
    # ```
    # 修法：显式传 --out 到暂存区；正式区由 swap-in / derive 统一换入
    #       （与 apply_motion_fades 的 --src/--out 同款处理）
    anim_state_staged = os.path.join(WORK, 'anim_state.json')
    os.makedirs(WORK, exist_ok=True)
    log('  → 重建 anim_state.json（暂存区 %s，不碰正式区）' % anim_state_staged)
    rc_as, so_as, _ = run(
        [PY, 'scripts/extract_anim_state.py', '--all', '--out', anim_state_staged],
        timeout=1800, echo=['产物', '模型'])
    # 消费端仍读暂存区（本轮刚生成的那份）
    anim_state_p = anim_state_staged
    if rc_as == 0 and os.path.isfile(anim_state_p):
        log('  ✅ anim_state.json 已重建（%.1f MB）'
            % (os.path.getsize(anim_state_p) / 1048576))
    else:
        # ═══ 2026-12-09 审核 H2：降级路径必须真的能触发 ═══
        # 旧实现用正式区的 isfile 判断，永远为 True ⇒ 降级形同虚设
        # 现在读的是本轮暂存区的文件，失败时才会走到这里
        fallback_p = os.path.join(ROOT, 'Output', 'gallery_v2', 'anim_state.json')
        if os.path.isfile(fallback_p):
            anim_state_p = fallback_p
            log('  ⚠️ 暂存区重建失败 rc=%d ⇒ 回退用正式区旧数据（转场时长可能滞后）'
                % rc_as)
        else:
            log('  ❌ 暂存区重建失败 rc=%d 且正式区也没有 ⇒ 跳过转场回写' % rc_as)
            anim_state_p = None

    if anim_state_p and os.path.isfile(anim_state_p):
        rc_f, so_f, _ = run(
            [PY, 'scripts/diag/apply_motion_fades.py', '--all', '--src', tgt, '--out', tgt],
            timeout=1800, echo=['改', '总计'])
        log(f'  转场时长回写 rc={rc_f}')
        for ln in (so_f or '').strip().splitlines()[-2:]:
            if ln.strip():
                log(f'    {ln.strip()}')
    else:
        log(f'  ⚠️ 跳过转场时长回写：{anim_state_p} 不存在（先跑 extract_anim_state）')

    gates = {}
    for name, argv in (('texorder', ['scripts/diag/l2d_texorder_check.py']),
                       ('tex_completeness', ['scripts/diag/l2d_tex_completeness.py']),
                       ('motion_audit', ['scripts/diag/l2d_motion_audit.py'])):
        rcg, sog, _ = run([PY] + argv, timeout=3600, echo=['shell', 'misassign', 'missing', '升序'])
        gates[name] = rcg
    # 🔴 2026-12-10 审核修：`.diag/l2d_motion_audit.json` 是**可选增强输入**，不是承重文件
    #   ## 原实现的问题
    #   ```
    #   audit = json.load(open(...)) if os.path.isfile(...) else {}
    #   ⇒ 文件不存在时静默返回 {} ⇒ 下游拿空 audit 继续跑，**没有任何提示**
    #   ⇒ 实测该文件当前并不存在（本机从未生成过）
    #   ```
    #   ## 修法
    #   ```
    #   缺失时明确打印一行，让"降级"可见；有则照旧读
    #   ```
    #   ## 归属（AGENTS.md 文档路由）
    #   `.diag` 是临时产物区，不放唯一副本。本文件属「可选增强」，
    #   缺失时管道仍应能完整跑通 —— 这一点已被 verify_pipeline_sync 记为软依赖。
    _audit_p = os.path.join(ROOT, '.diag', 'l2d_motion_audit.json')
    if os.path.isfile(_audit_p):
        audit = json.load(open(_audit_p, encoding='utf-8'))
    else:
        print('  [就绪] .diag/l2d_motion_audit.json 不存在 ⇒ 跳过动作审计增强（可选，不影响产物)')
        audit = {}
    return verdict('live2d', gates.get('texorder') == 0 and gates.get('tex_completeness') == 0,
                   f'motion 收尾 {len(summ)}/{want}'
                   + (f'（本次增量 {len(todo)} 个模型）' if todo is not None else '（--all）')
                   + f'；闸门 texorder={gates["texorder"]} '
                     f'tex_completeness={gates["tex_completeness"]}（motion_audit 恒 exit 0，只作参考：'
                     f'shell={audit.get("shell", "?")}）')


def st_audio(approved):
    # ⚠️ 这一步**没有暂存通道**：extract_cv_voice 直接写 Output/Audio 与 gallery_v2/skin_voice.json。
    # 上一版收了 approved 参数却没检查它 ⇒ "签字放行"对这一步是空话，跑一次就覆写一次正式区。
    # 降级台账**先跑**：它是只读的，且是"这一步到底该不该签字"的判据之一
    # （新增降级 = 游戏改了形状，这时候签 --approve audio 只会把猜的结果写进正式区）。
    rcg, sog, _ = run([PY, 'scripts/diag/check_degradation.py'], timeout=1800,
                      echo=['存量', '新增', 'OK', 'FAIL'])
    deg_line = next((l.strip() for l in (sog or '').splitlines()
                     if 'OK' in l or 'FAIL' in l), '降级台账没给结论（rc=%s）' % rcg)
    if 'audio' not in approved:
        rc2, so2, _ = run([PY, 'scripts/diag/voice_gap_audit.py'], timeout=1800,
                          echo=['缺口', '合计'])
        rc3, _, _ = run([PY, 'scripts/diag/l2d_voice_inventory.py'], timeout=600, echo=['合计'])
        # ⚠️ `voice_gap_audit` 的 rc **必须被消费**。它设计上恒 exit 0（结论是分类清单不是判据），
        # 所以 rc≠0 只有一个意思：**它自己崩了**。2026-10-03 实测这条被无视了一整天——
        # 换三元组时把它弄坏（ValueError），阶段结论照绿。恒 0 的辅助脚本一旦不看退出码，
        # 坏了也没有任何地方会变红，等于把"有没有坏"变成只有人工翻日志才知道。
        return verdict('audio', rcg == 0 and rc2 == 0 and rc3 == 0,
                       '只跑了两道只读语音审计 + 降级台账，一个音频包都没解码 · Output/Audio 未动'
                       f'（gap_audit rc={rc2} · inventory rc={rc3} · {deg_line}）'
                       + ('' if rcg == 0 else ' · 有新增降级，先判断再签字')
                       + ('' if rc2 == 0 else ' · gap_audit 崩了（它恒 exit 0，非 0 即故障）')
                       + ' · 未签字，请 --approve audio')
    rc, so, _ = run([PY, 'scripts/extract_cv_voice.py', '--all', '--skip-done',
                     '--work', WORK],
                    timeout=7200, echo=['包', '失败', '合计', '进度'])
    rc2, so2, _ = run([PY, 'scripts/diag/voice_gap_audit.py'], timeout=1800, echo=['缺口', '合计'])
    rc3, _, _ = run([PY, 'scripts/diag/l2d_voice_inventory.py'], timeout=600)
    # ⚠️ `extract_cv_voice` 的 rc 必须进判据：单包失败确实不反映到退出码（所以 rc=0 不等于全好，
    # 还要看两道审计），但它 **rc≠0 只有一种含义**——撞了致命前置（没有 cv 包 / 缺 vgmstream /
    # 抽查的台词磁盘缺文件），或者自己崩了。2026-10-21 复现：rc=2 时上一版只把它写在文案里，
    # 阶段照样判绿。
    return verdict('audio', rc == 0 and rc3 == 0 and rcg == 0 and rc2 == 0,
                   f'cv_voice rc={rc}（单包失败不反映到退出码；非 0 = 致命前置/崩溃，不是单包失败）；'
                   f'voice_gap_audit rc={rc2}（恒 exit 0，非 0 = 它自己崩了）；'
                   f'l2d_voice_inventory（可信）rc={rc3}；{deg_line}'
                   + ('' if rc == 0 else ' · ❌ cv_voice 非零退出：这一轮没解完，别把旧音频当新结果'))


def st_bg_export(approved, full):
    """源包 → Output/Raw 的背景图重导出（含新活动新增的 bg 包）。

    参数表
    ------
    approved : set  已签字放行的阶段 key 集合
    full     : bool 是否 --full（本阶段不区分增量：背景导出本来就是全目录扫）

    为什么单独一步、且不做增量裁剪
    ------------------------------
    `export_assets.py --target bg` 扫的是 9 个背景子目录（bg/commonbg/loadingbg/…），
    一个包里可能有多张同名纹理、还要做同名让位，和"按皮肤名增量"不是一套模型。
    硬接进立绘范围会漏图，所以只在新版本或明确要刷新背景时整段跑。

    ⚠️ 判据不能用退出码：`export_assets.py` 在部分失败时仍然 return 0，
       只看 `ExportStats.summary()` 打出的「失败: N」——必须读到且为 0。
    """
    if 'bg' not in approved:
        n_now = count(os.path.join(OUT, 'Raw', 'bg'), '*.png')
        return verdict('bg', True,
                       f'未签字 ⇒ 跳过（直接覆写 Output/Raw，无暂存通道）；'
                       f'现有 bg/ {n_now} 张 · 签字请 --approve bg')
    rc, so, se = run([PY, 'scripts/export_assets.py', '--target', 'bg'],
                     timeout=10800, echo=['导出完成', '成功:', '失败:', '耗时:'])
    txt = so + se
    m_bad = re.search(r'失败:\s*(\d+)', txt)
    if not m_bad:
        return verdict('bg', False,
                       '没读到「失败: N」汇总行 ⇒ 不能判完成（该脚本失败也 exit 0）')
    m_ok = re.search(r'成功:\s*(\d+)', txt)
    good, bad = (int(m_ok.group(1)) if m_ok else 0), int(m_bad.group(1))
    return verdict('bg', rc == 0 and bad == 0 and good > 0,
                   f'背景导出 成功{good} 失败{bad}')


def st_labels(approved, full):
    """重建「背景词根标签 + 音乐专辑索引」，并输出新增/未命名的漂移报告。

    参数表
    ------
    approved : set  已签字放行的阶段 key 集合；不在集合里只跑 --check
    full     : bool 是否 --full（本阶段与范围无关）

    未签字为什么只跑 --check
    ------------------------
    51 发布器会写 `inputs/gamecfg/bg_series_labels.json`，属于 inputs/ 权威输入区；
    按项目规则，写 inputs/ 必须先签字。--check 只跑断言、不写任何产物。
    """
    unlocked = 'labels' in approved
    argv = [PY, 'scripts/rebuild_labels.py'] + ([] if unlocked else ['--check'])
    rc, so, se = run(argv, timeout=3600,
                     echo=['标签漂移报告', '新增词根', '未命名', '新增曲目', '新增专辑',
                           '结论', '闸门：', '[WRITE]', '[FAIL]'])
    txt = so + se
    if rc != 0:
        bad = [l.strip()[:100] for l in txt.splitlines()
               if '[FAIL]' in l or '✗' in l][:2]
        return verdict('labels', False,
                       '重建失败：' + ('；'.join(bad) or '见日志末尾'))
    m_un = re.search(r'当前未命名词根 (\d+) 个', txt)
    m_tr = re.search(r'曲目 (\d+) 首', txt)
    unnamed = m_un.group(1) if m_un else '?'
    tracks = m_tr.group(1) if m_tr else '?'
    if not unlocked:
        return verdict('labels', True,
                       f'未签字 ⇒ 只跑 --check（未写产物）：未命名词根 {unnamed} 个 / '
                       f'曲目 {tracks} 首 · 签字请 --approve labels')
    m_new = re.search(r'本次新增词根 (\d+) 个', txt)
    new_n = m_new.group(1) if m_new else '0'
    return verdict('labels', True,
                   f'标签已重建：新增词根 {new_n} 个（未命名 {unnamed} 个）/ 曲目 {tracks} 首')


def st_bgm(approved, full):
    """BGM 补导：新 cue 包 → FLAC → bgm.json。

    参数表
    ------
    approved : set  已签字放行的阶段 key 集合；不在集合里只跑 --check
    full     : bool 是否 --full（本阶段与范围无关）

    ⚠️ 覆盖边界：只处理热更 `files/AssetBundles/cue/` 里的曲目。
       烤在 `base.apk` 基础层的曲子（如 8 首开服 BGM）不在热更清单里，
       要单独从模拟器 `assets/AssetBundles/cue/` 提取后放进 cue/，再跑本阶段。
    """
    unlocked = 'bgm' in approved
    argv = [PY, 'scripts/rebuild_bgm_library.py'] + ([] if unlocked else ['--check'])
    rc, so, se = run(argv, timeout=7200,
                     echo=['cue/bgm', '缺 ', '完成 ', '成功 ', '失败 ', '官方中文名',
                           '完成：', '[FAIL]'])
    txt = so + se
    if rc != 0:
        bad = [l.strip()[:100] for l in txt.splitlines() if '[FAIL]' in l][:2]
        return verdict('bgm', False,
                       '音乐补导失败：' + ('；'.join(bad) or '见日志末尾'))
    m = re.search(r'(?:缺|还有)\s*(\d+)', txt)
    n = m.group(1) if m else '?'
    if not unlocked:
        return verdict('bgm', True,
                       f'未签字 ⇒ 只跑 --check（未写产物）：待解码 {n} 首 · 签字请 --approve bgm')
    return verdict('bgm', True, f'音乐库已重建：待解码 {n} 首已处理 · bgm.json 已更新')


GALLERY_URL = 'http://127.0.0.1:8777/gallery_v2/cg_export.html'


def gallery_reachable(timeout=3.0):
    """CG 导出页的宿主（8777）在不在。**不能只看端口 listen**：这项目遇到过
    "端口在听但收连接吐 0 字节"的半死状态（docs/TROUBLESHOOTING.md §63 同类）。"""
    import urllib.request
    try:
        with urllib.request.urlopen(GALLERY_URL, timeout=timeout) as r:
            return r.status == 200 and bool(r.read(1))
    except Exception:
        return False


def _dir_fingerprint(d):
    """目录内容的 md5（相对路径 + 逐文件字节）。只用于判断"换入是否需要动手"。"""
    h = hashlib.md5()
    for root, dirs, files in os.walk(d):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(root, f)
            h.update(os.path.relpath(p, d).replace(os.sep, '/').encode('utf-8'))
            with open(p, 'rb') as fh:
                for b in iter(lambda: fh.read(1 << 20), b''):
                    h.update(b)
    return h.hexdigest()


def promote_staged(kind, stems):
    """把临时区里**本轮范围**的目录换入正式区（带备份）。

    Spine/Live2D 与立绘不同：`st_spine`/`st_live2d` 只写 `.diag/pipeline/`，
    而 CG 页读 `Output/Spine_v2`、画廊索引读 `Output/Live2D`。没有这一步，
    新皮肤会停在临时区：CG 只导旧目录（还能凑出「完成 N>0」的假绿），
    新 Live2D 模型则永远不进画廊。2026-10-23 实测 4/6 Spine + 2/3 Live2D 不在正式区。
    """
    src_root = os.path.join(WORK, kind)
    dst_root = os.path.join(OUT, kind)
    bak_root = os.path.join(OUT, '_OLD_bak',
                            f'{kind.lower()}_{time.strftime("%Y%m%d_%H%M")}')
    copied = replaced = skipped = failed = 0
    notes, touched = [], []
    os.makedirs(dst_root, exist_ok=True)
    for stem in stems or []:
        src = os.path.join(src_root, stem)
        dst = os.path.join(dst_root, stem)
        if not os.path.isdir(src):
            failed += 1
            notes.append(f'{stem}: 临时区缺目录')
            continue
        try:
            if not os.path.isdir(dst):
                shutil.copytree(src, dst)
                copied += 1
                touched.append(stem)
            elif _dir_fingerprint(src) == _dir_fingerprint(dst):
                skipped += 1
            else:
                os.makedirs(bak_root, exist_ok=True)
                shutil.copytree(dst, os.path.join(bak_root, stem))
                shutil.rmtree(dst)
                shutil.copytree(src, dst)
                replaced += 1
                touched.append(stem)
        except Exception as e:
            failed += 1
            notes.append(f'{stem}: {type(e).__name__}: {e}')
    for stem in touched:
        try:
            if _dir_fingerprint(os.path.join(src_root, stem)) != \
                    _dir_fingerprint(os.path.join(dst_root, stem)):
                failed += 1
                notes.append(f'{stem}: 换入后指纹不符')
        except Exception as e:
            failed += 1
            notes.append(f'{stem}: 复验失败 {type(e).__name__}: {e}')
    return copied, replaced, skipped, failed, notes, bak_root


def st_cg(full, approved):
    # 同上：CG 导出经画廊服务器**就地覆写 Output/CG_v2**，没有暂存区可退 ⇒ 未签字不许跑。
    if 'cg' not in approved:
        n_live = count(os.path.join(OUT, 'CG_v2'), '*.png')
        return verdict('cg', True,
                       f'正式区现有 {n_live} 张，本次一张都没重导（导出会直接覆写 Output/CG_v2，'
                       f'无暂存通道）· 未签字，请 --approve cg')
    todo, stop = scope_or_stop('cg', full, 'spinepainting')
    if stop is not None:
        return stop
    if todo is not None and not todo:
        return verdict('cg', True, '本次增量没有 Spine 皮肤包 ⇒ 跳过（Output/CG_v2 未动）')
    # ⚠️ 前置探活：CG 导出页来自 8777，服务器没起时 Chrome 停在错误页，
    #    run_cg_export 会空等到自己的 --timeout（实测 30 分 03 秒），界面只显示"仍在跑"。
    #    2026-10-23 用户因此白等两轮并断电；这里 3 秒判红，把下一步直接说出来。
    if not gallery_reachable():
        return verdict('cg', False,
                       '画廊服务器 8777 不可达 ⇒ CG 导出页打不开，脚本只会空等到超时。'
                       '先双击 Output\\gallery_v2\\启动资产浏览器.bat（确认页面能打开），再重跑本阶段。')
    if todo is not None:
        # CG 读正式区 Output/Spine_v2；本轮 Spine 只写临时区 ⇒ 先换入（带备份）。
        copied, replaced, skipped, failed, notes, bak = promote_staged('Spine_v2', todo)
        log(f'  Spine 换入正式区：新增 {copied} · 替换 {replaced} · 相同跳过 {skipped} · 失败 {failed}'
            + (f' · 备份 {bak}' if replaced else ''))
        if failed:
            return verdict('cg', False, 'Spine 换入失败：' + '；'.join(notes[:4]))
        # CG 页的候选列表来自 index.js；不重建索引，新皮肤会被 --only 过滤掉，
        # 只导已有的几张却仍能凑出「完成 N>0」的假绿（2026-10-23 实测 2/6）。
        rc_i, so_i, se_i = run([PY, 'scripts/build_gallery_index.py'], timeout=1800,
                               echo=['DONE'])
        if rc_i != 0:
            return verdict('cg', False,
                           f'重建索引失败 rc={rc_i} ⇒ CG 页找不到本轮 Spine：'
                           + ((so_i + se_i).strip().splitlines() or ['没输出'])[-1][:120])
    argv = [PY, 'scripts/diag/run_cg_export.py', '--size', '2400', '--extra', 'animFrame=1', '--redo']
    if todo is not None:
        argv += ['--only', ','.join(todo)]
    rc, so, _ = run(argv, timeout=7200, echo=['全部结束', '完成', '失败'])
    m = re.search(r'完成(\d+) 跳过(\d+) 失败(\d+)', so)
    if not m:
        tail = [l.strip()[:120] for l in (so or '').splitlines() if l.strip()][-2:]
        return verdict('cg', False,
                       f'没读到「完成N 跳过N 失败N」汇总行（rc={rc}）⇒ 不能判完成'
                       + (f'：{"；".join(tail)}' if tail else '（脚本没有输出收尾行，页面可能没加载）'))
    ok, skip, bad = map(int, m.groups())
    want = len(todo) if todo is not None else None
    if want is not None and ok + skip != want:
        d = want - ok - skip
        return verdict('cg', False,
                       f'CG 导出 完成{ok} 跳过{skip} 失败{bad}，但本轮范围 {want} 个 ⇒ '
                       f'{"少" if d > 0 else "多"} {abs(d)} 个'
                       '（正式区 Spine/索引仍缺这些皮肤；看上面的 Spine 换入日志）')
    return verdict('cg', bad == 0 and ok > 0,
                   f'CG 导出 完成{ok} 跳过{skip} 失败{bad}'
                   + (f'（范围 {len(todo)} 个皮肤）' if todo is not None else '（--full 全量）'))



# ---------------------------------------------------------- 6 review（出对照，不写正式）
def st_dorm3d(full, approved):
    """3D 宿舍：room.glb（场景）+ tianlangxing.glb（角色）→ Output/gallery_v2/dorm3d/。

    ## 为什么补这个阶段（2026-12-08）
    `gallery_src/room3d.html` 一直要读 `./dorm3d/{room.glb, tianlangxing.glb,
    room.character.json, room.views.json, room.lightmaps.json, lightmaps/}`，
    但 `update_pipeline.py` 里 **dorm3d 零命中** ⇒ 这 6 类文件从来没有产出通道，
    只能靠手工 `Copy-Item`（我上一轮就是这么做的，绕过了项目的「先暂存、验证过再换入」惯例）。

    ## 两个产物、两个脚本
    ```
    room.glb        ← scripts/dorm3d_room_to_gltf.py --out <目标>
    tianlangxing.glb← scripts/dorm3d_to_gltf.py <res包> --prefab <prefab包> --out <目标>
    ```
    ⚠️ 角色 GLB **必须带 `--prefab`**：`dorm3d_to_gltf.py` 的 docstring 写明
    「res 包里的 SMR 只指着占位材质 `Lit`；真材质由 prefab 的 SMR 以外链 PPtr 引用」
    ⇒ 不传 prefab 会得到 `textures=0`（实测首版 1373KB / 0 贴图，
      补 prefab 后 9654KB / 9 贴图）。

    ## 判据（都落在载荷上）
    · room.glb：读 GLB 头，`nodes ≥ 500` 且 `meshes ≥ 100`
    · tianlangxing.glb：读 GLB 头，`images ≥ 1`（有贴图才算过）
    """
    if 'dorm3d' not in approved:
        d = os.path.join(OUT, 'gallery_v2', 'dorm3d')
        n = count(d, '*.glb')
        return verdict('dorm3d', True,
                       f'现有 {n} 个 glb（room.glb + tianlangxing.glb）· 未签字，'
                       f'请 --approve dorm3d（会覆写 Output/gallery_v2/dorm3d/）')
    dst_dir = os.path.join(OUT, 'gallery_v2', 'dorm3d')
    os.makedirs(dst_dir, exist_ok=True)
    AB = os.path.join(ROOT, 'files', 'AssetBundles', 'dorm3d')
    if not os.path.isdir(AB):
        return verdict('dorm3d', False, f'源包不存在：{AB}（先确认 files junction 指向真实源包）')

    # ---- ① 房间 ----
    rc, so, se = run([PY, 'scripts/dorm3d_room_to_gltf.py',
                      '--out', os.path.join(dst_dir, 'room.glb')],
                     timeout=1800, echo=['产物', '总耗时', '节点', '锚点'])
    txt = so + se
    if rc != 0:
        return verdict('dorm3d', False, f'room.glb 失败 rc={rc}：'
                       + (txt.strip().splitlines() or ['没输出'])[-1][:120])

    # ---- ② 角色 ----
    # ⚠️ 源包里的 `res/<name>` 与 `prefabs/<name>` 都是**文件**（AssetBundle），
    #    不是目录 —— 首版用 isdir 判据直接判红（2026-12-08 实测踩到）。
    res_p = os.path.join(AB, 'character', 'tianlangxing_db', 'res',
                         'tianlangxing_noshoes')
    pre_p = os.path.join(AB, 'character', 'tianlangxing_db', 'prefabs',
                         'tianlangxing_noshoes')
    for lbl, p in (('res', res_p), ('prefabs', pre_p)):
        if not os.path.isfile(p):
            return verdict('dorm3d', False,
                           f'角色包不存在（缺文件）：{lbl} -> {p}')
    rc2, so2, se2 = run([PY, 'scripts/dorm3d_to_gltf.py', res_p,
                         '--prefab', pre_p,
                         '--out', os.path.join(dst_dir, 'tianlangxing.glb')],
                        timeout=1800, echo=['读回', '断言', '节点'])
    t2 = so2 + se2
    if rc2 != 0:
        return verdict('dorm3d', False, f'tianlangxing.glb 失败 rc={rc2}：'
                       + (t2.strip().splitlines() or ['没输出'])[-1][:120])

    # ---- ③ 载荷判据（读 GLB 头，不看"文件存在"）----
    def glb_meta(p):
        try:
            raw = io.open(p, 'rb').read()
            if raw[:4] != b'glTF':
                return None
            jlen = int.from_bytes(raw[12:16], 'little')
            j = json.loads(raw[20:20 + jlen].decode('utf-8'))
            return {'nodes': len(j.get('nodes') or []),
                    'meshes': len(j.get('meshes') or []),
                    'skins': len(j.get('skins') or []),
                    'images': len(j.get('images') or []),
                    'tex': len(j.get('textures') or [])}
        except Exception:
            return None

    r_room = glb_meta(os.path.join(dst_dir, 'room.glb'))
    r_char = glb_meta(os.path.join(dst_dir, 'tianlangxing.glb'))
    if not r_room or not r_char:
        return verdict('dorm3d', False, 'GLB 头读不出（文件损坏或不是 glTF）')

    ok = (r_room['nodes'] >= 500 and r_room['meshes'] >= 100
          and r_char['images'] >= 1 and r_char['skins'] >= 1)
    return verdict('dorm3d', ok,
                   f"room.glb nodes={r_room['nodes']} meshes={r_room['meshes']} | "
                   f"tianlangxing.glb skins={r_char['skins']} images={r_char['images']} "
                   f"meshes={r_char['meshes']}"
                   + ('' if ok else '  ← 判据未过（room 需 nodes>=500 & meshes>=100；'
                                    'char 需 images>=1 & skins>=1）'))


def st_bg_meta(approved):
    """背景元数据 `Output/gallery_v2/bg_meta.json`（背景库页的唯一数据源）。

    ## 为什么补这个阶段（2026-12-08）
    `update_pipeline.py` 原来只在 `labels` 阶段的 `writes` **描述文字**里提到
    `bg_meta`，**没有任何一步真的调用 `build_bg_meta.py`** ⇒ 该文件从来没有产出通道。

    ## ⚠️ 三重循环依赖（本项目既有设计缺陷）
    ```
    ① bg_meta ↔ bg_char_flags
       build_bg_meta 要 bg_char_flags.json
       publish_bg_char_flags.gate() 要 bg_meta.json
    ② bg_meta ↔ bg_root_labels
       build_bg_meta:540 断言 len(bg_root_labels.labels) >= 15
       50_publish_bg_roots:70 要读 bg_meta.json
    ③ 标注陈旧键：标注里有、盘上已无的图会让 counts 断言不成立
    ```
    ⇒ 本阶段按这个顺序打破：
       1) `diag/break_bg_cycle.py`    从 annotations/ 正本合并 bg_char_flags
       2) `diag/break_bg_cycle2.py`   root 从 Raw 文件名算 bg_root_labels
       3) `build_bg_meta.py`          （--allow-unlabeled 见下）
       4) `make_bg_thumbs.py`
    ⚠️ `--allow-unlabeled` 的使用条件：新场景图还没人工标注时，
       **未判图不带 `has_char`、默认视图照常显示**（不静默隐藏）。
       这是 `build_bg_meta` 自己提供的降级开关，不是绕过闸门。
    """
    if 'bg.meta' not in approved:
        p = os.path.join(OUT, 'gallery_v2', 'bg_meta.json')
        n = 0
        if os.path.isfile(p):
            try:
                n = len((json.load(io.open(p, encoding='utf-8')).get('items') or []))
            except Exception:
                n = -1
        return verdict('bg.meta', True,
                       f'现有 bg_meta.json {n} 条 · 未签字，请 --approve bg.meta')

    steps = [
        ('bg_char_flags', [PY, 'scripts/diag/break_bg_cycle.py']),
        ('bg_root_labels', [PY, 'scripts/diag/break_bg_cycle2.py']),
        ('bg_meta', [PY, 'scripts/build_bg_meta.py', '--allow-unlabeled']),
        ('bg_thumbs', [PY, 'scripts/make_bg_thumbs.py']),
    ]
    for label, argv in steps:
        rc, so, se = run(argv, timeout=3600, echo=['WRITE', '完成', '条', 'FAIL'])
        if rc != 0:
            tail = [l.strip()[:100] for l in (so + se).strip().splitlines() if l.strip()][-2:]
            return verdict('bg.meta', False,
                           f'{label} 失败 rc={rc}：{"；".join(tail) or "没输出"}')

    p = os.path.join(OUT, 'gallery_v2', 'bg_meta.json')
    n_items = 0
    try:
        n_items = len(json.load(io.open(p, encoding='utf-8')).get('items') or [])
    except Exception as e:
        return verdict('bg.meta', False, f'bg_meta.json 读不出：{e}')
    # ⚠️ `bg_thumbs` 是**分目录**结构（`bg_thumbs/<类目>/<名>.webp`），
    #    不是平铺 —— 首版用平铺 glob 得 0（2026-12-08 实测踩到）。
    #    这里递归数，且只认图片扩展名（目录里还有 .gitkeep 之类）。
    n_thumb = 0
    td = os.path.join(OUT, 'gallery_v2', 'bg_thumbs')
    if os.path.isdir(td):
        for _root, _dirs, _files in os.walk(td):
            n_thumb += sum(1 for f in _files
                           if f.lower().endswith(('.webp', '.jpg', '.jpeg', '.png')))
    ok = n_items > 0 and n_thumb > 0
    return verdict('bg.meta', ok,
                   f'bg_meta {n_items} 条 · 缩略图 {n_thumb} 张（递归）'
                   + ('' if ok else '  ← 判据未过（条数与缩略图都必须 > 0）'))


def st_review(full=False):
    lines = []
    chg, new_only, todo, older_blocked = [], [], [], []
    stale_ignored = 0
    p_new = os.path.join(WORK, 'Paintings_v2')
    live_p = os.path.join(OUT, 'Paintings_v2')
    # ⚠️ 每次 review 先把上一批的对照图移进 archive：面板的 `glob_sheets()` 读的是
    #    WORK 顶层所有 png/jpg，不清理就会把 10-01 的 cmp/crop 排在新表前面
    #    （2026-10-23 用户实测：以为这次没出表）。归档不是删除，仍可去 archive 里看。
    arch = os.path.join(WORK, 'archive', 'sheets_' + time.strftime('%Y%m%d_%H%M%S'))
    moved = failed = 0
    old_sheets = glob.glob(os.path.join(WORK, '*.png')) + glob.glob(os.path.join(WORK, '*.jpg'))
    for f in old_sheets:
        try:
            os.makedirs(arch, exist_ok=True)
            shutil.move(f, arch)
            moved += 1
        except OSError:
            failed += 1
    if moved:
        try:
            arch_note = os.path.relpath(arch, ROOT)
        except ValueError:          # 测试把 WORK 放到别的盘符时 relpath 会抛
            arch_note = arch
        lines.append(f'旧对照图归档 {moved} 张 → {arch_note}')
    if failed:
        lines.append(f'⚠️ {failed} 张旧图被占用，没能归档（会继续出现在列表里）')
    if os.path.isdir(p_new) and os.path.isdir(live_p):
        all_news = [os.path.basename(x)[:-4] for x in glob.glob(os.path.join(p_new, '*.png'))]
        news = all_news
        # 增量模式下只认本轮范围（scope_state），防止临时区囤积的旧图混进对比表
        # （2026-12-26 真实事故：12-15/16 旧临时区 4,571 张残留盖过 12-24/25 定向修复）。
        if not full:
            mode, payload = scope_state(False)
            if mode == 'ok':
                scope_set = set(stems_for('painting', payload, main_only=True))
                news = [s for s in all_news if s in scope_set]
                stale_ignored = len(all_news) - len(news)
        same_n = 0
        for s in news:
            sp, lp = os.path.join(p_new, s + '.png'), os.path.join(live_p, s + '.png')
            if not os.path.isfile(lp):
                new_only.append(s)          # 线上根本没有 = 必须换入的新皮肤
                continue
            if hashlib.md5(open(sp, 'rb').read()).digest() != hashlib.md5(open(lp, 'rb').read()).digest():
                # 双重纵深防护：临时区文件比正式区更旧（>1s）时拒绝列入待换入，防倒车覆盖。
                if os.path.getmtime(sp) < os.path.getmtime(lp) - 1.0:
                    older_blocked.append(s)
                else:
                    chg.append(s)
            else:
                same_n += 1
        # ⚠️ 换入清单以前只收"线上已有且内容不同"的 ⇒ 新增皮肤永远进不了清单：
        # review 报「与线上不同 0 张」、swap-in 报「清单为空」，用户跑完更新却什么都没有。
        todo = sorted(set(new_only) | set(chg))
        if stale_ignored > 0:
            lines.append(f'已忽略临时区非本轮残留 {stale_ignored} 张')
        if older_blocked:
            older_blocked.sort()
            lines.append(f'⚠️ 拦截 {len(older_blocked)} 张比正式区更旧的临时区残留，防倒车覆盖：'
                         f'{", ".join(older_blocked[:5])}')
        open(os.path.join(WORK, 'changed_paintings.txt'), 'w', encoding='utf-8') \
            .write('\n'.join(todo))
        open(os.path.join(WORK, 'new_paintings.txt'), 'w', encoding='utf-8') \
            .write('\n'.join(sorted(new_only)))
        # 36 个文件不是 36 个皮肤：按 ship_meta 的 base_painting/skin_name 归组，
        # 主屏和 detail 直接说「N 个文件 / G 组 / S 个皮肤」（2026-10-23 用户对不上 4 角色/9 皮肤）。
        try:
            smeta = json.load(open(os.path.join(OUT, 'ship_meta.json'), encoding='utf-8'))
        except Exception:
            smeta = {}
        def _gk(s):
            m = smeta.get(s) or {}
            return (m.get('base_painting') or s,
                    m.get('skin_name') or m.get('cn') or s,
                    m.get('cn') or s)
        groups = {}
        for s in todo:
            groups.setdefault(_gk(s), []).append(s)

        def _rep(k, files):
            """一组变体里挑一张代表图：优先 base_painting 本身，其次不带 _n/_hx/_hei 的。"""
            bp = k[0]
            for f in sorted(files):
                if f == bp:
                    return f
            for f in sorted(files):
                if not re.search(r'_(n|hx|hei)$', f):
                    return f
            return sorted(files)[0]

        def _unknown(k):
            s = str(k[2] or '')
            return (not s) or ('?' in s) or ('？' in s)

        skin_groups = [(k, v) for k, v in groups.items()
                       if k[1] and k[2] and k[1] != k[2] and not _unknown(k)]
        base_groups = [(k, v) for k, v in groups.items()
                       if k[1] == k[2] and not _unknown(k)]
        sil_groups = [(k, v) for k, v in groups.items() if _unknown(k)]
        lines.append(f'立绘：临时区 {len(news)} 张 · 线上新增 {len(new_only)} 个文件'
                     f'（{len(groups)} 组 / {len(skin_groups)} 个皮肤） · 内容有变 {len(chg)}'
                     f' · 逐字节相同 {same_n}')

        def _mk(items, out):
            names = [_rep(k, fs) for k, fs in items]
            if not names:
                return
            run([PY, 'scripts/diag/make_pair_sheet.py', '--old', live_p, '--new', p_new,
                 '--names', ','.join(names), '--out', os.path.join(WORK, out),
                 '--cell', '260'], timeout=1800, echo=['成对', '已写出', '线上没有'])

        # 一张表只放 12 对时，前 12 个文件全是同一批变体，看起来像"只有几个"（2026-10-23）。
        # 改成按皮肤/本体各出一张：9 个皮肤一张、5 个新船本体一张；黑影只列表不入表。
        _mk(base_groups, 'sheet_paintings_bases.png')
        _mk(skin_groups, 'sheet_paintings.png')
        if sil_groups:
            lines.append(f'（另 {len(sil_groups)} 个剧情黑影未入对照表，名字是 ???）')
    else:
        lines.append(f'立绘：暂存区/正式区缺一侧（暂存 {os.path.isdir(p_new)} · 正式 {os.path.isdir(live_p)}）'
                     f'⇒ 先跑第 2 步的重导')
    hl = scan_hardlinks([os.path.join(live_p, s + '.png') for s in todo])
    lines.append(f'⚠️ 硬链待断 {len(hl)} 个（不断则"写一个变两个"，见 §64）')
    open(os.path.join(WORK, 'hardlinks.txt'), 'w', encoding='utf-8').write('\n'.join(hl))
    return verdict('review', True, ' | '.join(lines))


# ---------------------------------------------------------- 7 换入（live，必须签字）
def st_swapin(approved):
    if 'swap-in' not in approved:
        return verdict('swap-in', True, '未签字 ⇒ 跳过，请 --approve swap-in')
    lst = os.path.join(WORK, 'changed_paintings.txt')
    if not os.path.isfile(lst) or not open(lst, encoding='utf-8').read().strip():
        return verdict('swap-in', True, '没有待换入的立绘（清单为空）')
    stems = [l.strip() for l in open(lst, encoding='utf-8') if l.strip()]
    p_new = os.path.join(WORK, 'Paintings_v2')
    live_p = os.path.join(OUT, 'Paintings_v2')
    older_refused = [
        s for s in stems
        if os.path.isfile(os.path.join(p_new, s + '.png'))
        and os.path.isfile(os.path.join(live_p, s + '.png'))
        and os.path.getmtime(os.path.join(p_new, s + '.png'))
            < os.path.getmtime(os.path.join(live_p, s + '.png')) - 1.0
    ]
    if older_refused:
        return verdict('swap-in', False,
                       f'拒绝换入：{len(older_refused)} 张临时区立绘比正式区更旧'
                       f'（{", ".join(older_refused[:5])}），请清理临时区旧图并重跑 review')
    hl = [l for l in open(os.path.join(WORK, 'hardlinks.txt'), encoding='utf-8') if l.strip()]
    bak = os.path.join(OUT, '_OLD_bak', f'pipeline_{time.strftime("%Y%m%d_%H%M")}')
    argv = [PY, 'scripts/diag/painting_swap_in.py', '--list', lst,
            '--from', os.path.join(WORK, 'Paintings_v2'), '--bak', bak]
    if hl:
        argv.append('--break-hardlink')
    rc, so, _ = run(argv, timeout=3600, echo=['换入', '备份', 'nlink', '拒绝'])
    ok = rc == 0
    note = ''
    if ok and stems:
        # 换进正式区的那一刻才是"已还原"成立的时刻 —— 溯源台账必须在此刻记
        # （源包哈希与产物一一对上，将来 prune 才有依据判断"这个源包删了也不丢东西"）
        _, sor, _ = run([PY, 'scripts/asset_ledger.py', 'record', '--type', 'painting',
                         '--stems', ','.join(stems)], timeout=1800, echo=['溯源已记'])
        note = '；台账：' + ((sor or '').strip().splitlines() or ['没输出'])[-1][:70]
    return verdict('swap-in', ok, f'painting_swap_in rc={rc}；备份 {bak}；'
                                  f'本次{"已" if hl else "无需"}断硬链{note}')



def st_l2d_configs(approved):
    """L2D 运行时配置派生（11 个配置，按依赖序）。

    ## 为什么需要这个阶段（2026-12-09 用户指出）
    ```
    画廊运行时 fetch 15 个 JSON，update_pipeline 只覆盖 4 个
    ⇒ 重建时 11 个配置不会重新生成 ⇒ 要么缺失、要么是过期数据

    实测：Output/gallery_v2/costume_params.json 磁盘 848.3KB
          而生成器现在输出 61.2KB ⇒ 磁盘产物早已过期
    ```

    ## 依赖顺序（不可乱）
    ```
    ① 基础层（只读资产，无配置依赖）
       build_moc3_params.py          → moc3_params.json
       build_moc3_param_ranges.py    → moc3_param_ranges.json
       build_l2d_shift.py            → ship_l2d_shift.json
       extract_l2d_runtime_meta.py   → l2d_runtime_meta.json
    ② 从 ① 派生
       build_param_drawables.py      → param_drawables.json
       build_curve_nature.py         → curve_nature.json
       build_motion_curve_sets.py    → motion_curve_sets.json
       build_motion_chain_map.py     → motion_chain.json
    ③ 行为层（读 ship_l2d + ①②）
       build_costume_params.py       → costume_params.json
       build_ship_l2d_map.py         → ship_l2d_map.json
       build_l2d_behavior.py         → l2d_behavior/
    ④ 命中与互动区
       diag/extract_raycast_order.py → hitarea_order.json
       diag/l2d_touch_drawable_scan.py → .work/touch_drawables.json
       diag/l2d_toucharea_export.py  → touchareas.json
    ```

    ## judge 判据（不看退出码 —— 这些脚本失败也可能 exit 0）
    ```
    每个产物：文件存在 + 大小 > 阈值 + JSON 可解析 + 顶层非空
    ```
    """
    if 'l2d_configs' not in approved:
        return verdict('l2d_configs', True, '未签字 ⇒ 跳过，请 --approve l2d_configs')

    G = os.path.join(OUT, 'gallery_v2')
    # ═══════════════════════════════════════════════════════════════
    # 依赖顺序（2026-12-09 审核发现两处倒置，已重排）
    #
    # ## 审核实测的真实依赖（不是推测）
    # ```
    # build_costume_params.py:230   sys.exit('缺 ship_l2d_map.json：先跑 build_ship_l2d_map.py')
    #                               ⇒ costume_params **硬依赖** ship_l2d_map
    # build_motion_chain_map.py:65  读 costume_params.json
    #                          :71  要求 r['n_drawables'] > 0
    #                               ⇒ motion_chain **依赖** costume_params
    # ```
    # ## 第一版错在哪
    # ```
    # ① 顺序写成 motion_chain → costume_params → ship_l2d_map
    #    ⇒ 干净树上 costume_params 跑在 ship_l2d_map 之前 ⇒ 必 sys.exit ⇒ 判红
    #    ⇒ 第一版声称"按依赖序"是错的（审核实测复现）
    # ```
    # ## 重排后：ship_l2d_map → costume_params → motion_chain
    # ═══════════════════════════════════════════════════════════════
    STEPS = [
        # ① 基础层（只读资产，无配置依赖）
        ('build_moc3_params.py',        'moc3_params.json',          100_000),
        ('build_moc3_param_ranges.py',  'moc3_param_ranges.json',    100_000),
        ('build_l2d_shift.py',          'ship_l2d_shift.json',        10_000),
        ('extract_l2d_runtime_meta.py', 'l2d_runtime_meta.json',      10_000),

        # ② 从 ① 派生（只读资产 + ①）
        # ⚠️ build_param_drawables.py 有两条路径（2026-12-09 实测）：
        #    · 无参    → 只汇总 .diag/param_drawables_probe.json（不进版本库）
        #    · --probe → 起浏览器逐参数测 drawable 位移
        # 真判据是「几何事实」，方向正确。
        # 但 --probe 依赖 CDP，本机实测不稳定（用户指出：内置无头浏览器不可靠，
        # 应改用外置 Edge）。⇒ 列为 OPTIONAL，失败不判红。
        # ⚠️ 后果必须记账：从零重建时该产物缺失 ⇒ costume_params 退化为只用曲线判据
        #    ⇒ 换装面板的驱动件信息静默丢失。bootstrap_rebuild --plan 应列此缺口。
        ('build_param_drawables.py',    'param_drawables.json',      100_000, [], True),
        ('build_curve_nature.py',       'curve_nature.json',         100_000),
        ('build_motion_curve_sets.py',  'motion_curve_sets.json',    100_000),

        # ③ 行为层（严格顺序：map → costume → chain）
        # ⚠️ anim_state.json **不在这里**（2026-12-09 审核发现时序倒置）
        #    它必须由 st_live2d 在 apply_motion_fades 之前重建，
        #    否则 live2d 阶段读的是上一轮的数据（滞后一版）。
        #    见 st_live2d 里「重建 anim_state.json」那段。
        ('build_ship_l2d_map.py',       'ship_l2d_map.json',          10_000),
        ('build_costume_params.py',     'costume_params.json',        10_000),
        ('build_motion_chain_map.py',   'motion_chain.json',          10_000, ['--write']),

        # 🔴 2026-12-10：**必须紧跟 build_motion_chain_map 之后**
        #    ## 为什么
        #    ```
        #    build_motion_chain_map.py 生成 motion_chain.json 时**不写** clip_state_carry
        #    （实测 264 个模型全空），只有 build_clip_state_carry.py 才写
        #    ⇒ 若只跑前一个，clip_state_carry 被清空 ⇒ 又回到断链状态
        #    ## 断链的实际后果（页面注释自己写明了）
        #    ```
        #    index.html:4955-4975：
        #      carry 一个都没读 ⇒ 换动作时连续摆位参数（All_X/All_Y/Man_Angle）
        #      被擦回 moc3 默认 ⇒ 画面在切动作瞬间「跳回原位」（用户报的「衔接不干脆」）
        #    ## 实测（修复前后）
        #    ```
        #    修复前：__l2GateInfo() → {"gated":0,"carry":0,"state":0,"clips":0}
        #    修复后：__l2GateInfo() → {"gated":2,"carry":271,"state":283,"clips":110}
        #            （feiteliekaer_4）
        #    ```
        #    ## 顺带写入 gated_params
        #    ```
        #    同一脚本还会写 models[*].gated_params（预计算的门控参数，前端只读）
        #    实测全库 218/264 模型非空，合计 1938 个
        #    ```
        ('build_clip_state_carry.py',   None,                         0, ['--all', '--write']),

        # 🔴 2026-12-10 补：3 个 build_* 孤儿接入（审核员 audit-carry-split 的 C 项）
        #    ## 为什么必须在这里
        #    ```
        #    这三个都写 motion_chain.json / ship_l2d_map.json，
        #    而 build_motion_chain_map.py（L1847）会**重写**整个文件
        #    ⇒ 必须排在它之后，否则被覆盖
        #    ⇒ 且必须在 split_big_configs.py 之前，否则分片拿到旧数据
        #    ```
        #    ## ⚠️ 参数必须是 --apply 不是 --write
        #    ```
        #    逐个读源码确认：
        #      build_state_set_from_interaction.py:36  apply = '--apply' in args
        #      build_talisman_state.py:124             apply = '--apply' in args
        #      build_map_state_sets.py:43              apply = '--apply' in args
        #      build_cg_slots.py:176                   if '--apply' in sys.argv and res:
        #    ⇒ 传 --write 会被**静默忽略** ⇒ 每次管线跑都是预览模式、什么都不写
        #    ⇒ 这正是 AGENTS.md 点名的「rc=0 但一个字节都不写」同类缺陷
        #    ```
        #    ## 实测缺口（本轮发现）
        #    ```
        #    motion_chain.json 在管线里只有 build_motion_chain_map + clip_state_carry 两个写入者
        #    而这 3 个 build_* 都不在 STEPS ⇒ 手工跑一次就破坏一致性
        #    ```
        ('build_state_set_from_interaction.py', 'motion_chain.json', 10_000, ['--apply']),
        ('build_talisman_state.py',             'motion_chain.json', 10_000, ['--apply']),
        ('build_map_state_sets.py',             'ship_l2d_map.json', 10_000, ['--apply']),
# 🔴 2026-12-12 补：参数量程表（V17-b 缺口① 数据段）
#    真源 live2dpainting.lua:169-175 SetParaRange（type=="table" 才生效）
#    ⇒ 有效量程只在 inputs/azdata/azdata_ship_skin_template.json 的 94 个字典里
#       （另一份 ship_skin_template.json 是字符串形态，真源会全跳过）
#    消费方：C# FixedReactRange(0x3B83D97) 按 paraRanges 钳 react 期间的参数
#    ⚠️ 本轮只落**数据**；页面侧的钳制（look/react_pos 两通道）尚未接 ⇒ 先备料
#    ⚠️ 第三项是**产物最小字节数**（不是 mtime 秒数）：实测产物 8482 B ⇒ 阈值须 < 8482，
#       否则该步每次必判 TOO_SMALL、阶段不可能全绿（audit-para-apply 抓出）
('build_para_range.py',                  'ship_para_range.json', 1_000,  ['--apply']),
        ('build_cg_slots.py',                   'index.json',        1_000,  ['--apply']),
        #   ⚠️ 审核修：原写 'cg_slots.json' 是错的 —— 该脚本 L165 写的是
        #      **.diag/cg_slots.json**（gitignored 中间件），
        #      --apply 真正落盘的是 **Output/gallery_v2/index.json** 的 sk.cgSlot + counts.cgSlots
        #      ⇒ 产物判据必须指向 index.json，否则管线永远 MISSING cg_slots.json
        # 🔴 2026-12-10 补：最后 3 个真孤儿接入（白名单机制的产出）
        #    ## 为什么是这 3 个
        #    ```
        #    加白名单后真孤儿只剩 3 个，它们同时满足：
        #      · 写 Output/gallery_v2 下的正式产物
        #      · 产物被页面消费（bgv_anchor → 背景锚点、bgv_content_bbox → 内容包围盒、
        #        face_names → 脸部编号名）
        #      · 名字是 build_* 而非探索/文档/手工工具
        #    ```
        #    ## 门禁差异（逐个确认过）
        #    ```
        #    build_bgv_anchor.py        --apply 门禁
        #    build_bgv_content_bbox.py  --apply 门禁
        #    build_face_names.py        **无门禁**，纯派生（读 gamecfg+index.json 重建）
        #    ```
        ('build_bgv_anchor.py',       'bgv_anchor.json',       1_000, ['--apply']),
        ('build_bgv_content_bbox.py', 'bgv_content_bbox.json', 1_000, ['--apply']),
        ('build_face_names.py',       'face_names.json',       1_000),
        # ⚠️ 2026-12-09 审核发现：build_motion_chain_map.py 的写盘在 `if args.write:` 里
        #    （L654-660 只定义 --diag/--write/--models/--show-params，L698 才写）
        #    ⇒ 无参跑完 264 个模型、打印满屏摘要、rc=0，但**一个字节都不写**
        #    ⇒ 与 build_l2d_behavior 同一缺陷形态（修了一个、下一个接着红）
        #    ⇒ 必须显式传 --write
        # ⚠️ 2026-12-09 审核发现：build_l2d_behavior.py **无参时只打印用法然后 return**
        #    （L762-764：if not names: print('用法...'); return）
        #    ⇒ 第一版不带参数调用 ⇒ 永不写盘 ⇒ _index.json 保持旧值 1711B
        #    ⇒ 配上阈值 2000 ⇒ 该步骤**恒红**，阶段不可能全绿
        #    ⇒ 必须显式传 --all --apply
        ('build_l2d_behavior.py',       'l2d_behavior/_index.json',    1_500, ['--all', '--apply']),

        # ④ 命中与互动区
        ('diag/extract_raycast_order.py', 'hitarea_order.json',        1_000),
        ('diag/l2d_touch_drawable_scan.py', None, 0),   # 中间产物
        ('diag/l2d_toucharea_export.py', 'touchareas.json',            1_000),

        # 🔴 2026-12-10：**必须放末尾**（分片依赖前面所有生成器写完）
        #    ## 为什么必须接入
        #    ```
        #    split_big_configs.py 把 5 个大配置按模型分片：
        #      curve_nature / motion_curve_sets / param_drawables /
        #      moc3_param_ranges / motion_chain
        #    不在管线里 ⇒ 全量重建后须手动跑 --apply
        #    ⇒ 忘了跑 ⇒ 前端整文件 fetch ⇒ motion_chain 64.8 MB 每次切模型都下
        #    ```
        #    ## 分片后的效果（实测）
        #    ```
        #    motion_chain.json  64.8 MB → 264 个文件，单模型均值 250 KB
        #    前端 l2dLoadMaybeSplit 先试 _index.json 再按模型取
        #    ⇒ 单次加载从 64.8 MB 降到 250 KB
        #    ```
        ('split_big_configs.py',        'motion_chain/_index.json',   1_000, ['--apply']),
    ]

    oks, fails = [], []
    optional_fails = []
    for step_item in STEPS:
        # 支持三种形态：
        #   (script, product, min_bytes)
        #   (script, product, min_bytes, extra_args)
        #   (script, product, min_bytes, extra_args, optional)
        extra_args, optional = [], False
        if len(step_item) >= 5:
            script, prod, min_bytes, extra_args, optional = step_item[:5]
        elif len(step_item) == 4:
            script, prod, min_bytes, extra_args = step_item
        else:
            script, prod, min_bytes = step_item
        sp = os.path.join(ROOT, 'scripts', script)
        if not os.path.isfile(sp):
            (optional_fails if optional else fails).append((script, 'SCRIPT_MISSING'))
            log(f'  {"⚠️" if optional else "❌"} {script} 不存在')
            continue

        # ═══ 执行前快照产物状态（2026-12-09 审核发现 blocker）═══
        # ## 为什么必须快照
        # ```
        # 第一版判据只看「文件存在 + 大小 + 可解析 + 顶层非空」
        # ⇒ 磁盘上有上一轮残留产物 ⇒ 即使脚本 rc=0 但完全不写盘，判据仍绿
        # 审核实测（spy 让 rc=0 且不写盘）：
        #   build_ship_l2d_map rc=0 不写盘 → ok=True 14/14 成功
        #   build_costume_params rc=0 不写盘 → ok=True 14/14 成功
        # ⇒ 这是"读载荷但读的是上一轮载荷"，与 DoD 6.5 的精神相悖
        # ```
        # ## 修法
        # ```
        # 执行前记 (mtime, size)；执行后要求 mtime 前进（或 size 变化）
        # 例外：optional 步骤可能用已有产物（param_drawables），允许不变
        # ```
        pre_stat = None
        if prod:
            pp = os.path.join(G, prod)
            if os.path.isfile(pp):
                st0 = os.stat(pp)
                pre_stat = (st0.st_mtime_ns, st0.st_size)

        t0 = time.time()
        rc, so, se = run([PY, sp] + list(extra_args), timeout=7200, echo=[])
        dt = time.time() - t0
        if rc != 0:
            (optional_fails if optional else fails).append((script, f'RC={rc}'))
            log(f'  {"⚠️ 可选" if optional else "❌"} {script} rc={rc} ({dt:.1f}s) {(se or "")[-160:]}')
            continue
        if prod is None:          # 无产物可判（中间产物）
            oks.append((script, 'OK'))
            log(f'  ✅ {script} (中间产物) ({dt:.1f}s)')
            continue
        p = os.path.join(G, prod)
        if not os.path.isfile(p):
            (optional_fails if optional else fails).append((script, f'MISSING {prod}'))
            log(f'  {"⚠️ 可选" if optional else "❌"} {script} 未产出 {prod}')
            continue
        sz = os.path.getsize(p)
        if sz < min_bytes:
            (optional_fails if optional else fails).append((script, f'TOO_SMALL {prod}={sz}'))
            log(f'  {"⚠️ 可选" if optional else "❌"} {script} {prod} 只有 {sz} 字节（<{min_bytes}）')
            continue
        try:
            d = json.load(io.open(p, encoding='utf-8'))
            if not d:
                (optional_fails if optional else fails).append((script, f'EMPTY {prod}'))
                log(f'  {"⚠️ 可选" if optional else "❌"} {script} {prod} 顶层为空')
                continue
        except Exception as e:
            (optional_fails if optional else fails).append((script, f'BAD_JSON {prod}'))
            log(f'  {"⚠️ 可选" if optional else "❌"} {script} {prod} JSON 解析失败: {str(e)[:80]}')
            continue

        # ═══ 新鲜度检查：产物必须比执行前新 ═══
        if pre_stat is not None and not optional:
            st1 = os.stat(p)
            now_stat = (st1.st_mtime_ns, st1.st_size)
            if now_stat == pre_stat:
                fails.append((script, f'STALE {prod}（执行前后完全一致）'))
                log(f'  ❌ {script} {prod} 未更新（mtime+size 完全一致 ⇒ 可能没写盘）')
                continue

        oks.append((script, f'{prod} {sz//1024}KB'))
        log(f'  ✅ {script} → {prod} {sz//1024}KB ({dt:.1f}s)')

    ok = not fails
    detail = f'{len(oks)}/{len(STEPS)} 成功'
    if optional_fails:
        detail += f'；可选失败 {[f[0] for f in optional_fails]}（不判红）'
    if fails:
        detail += f'；必需失败: {[f[0]+":"+f[1] for f in fails]}'
    return verdict('l2d_configs', ok, detail)


def st_derive(approved):
    """缩略图 → **台词表** → 画廊索引 → 部署硬链。

    ⚠️ 为什么台词表（`Output/gallery_v2/skin_words.json`）必须在这里重建（2026-10-21）：
    它由 `inputs/gamecfg/{ship_skin_words,character_voice,name_code}.json` + `skin_voice.json`
    join 出来（`scripts/build_skin_words.py`），而 `build_gallery_index.py` 直接读它
    （缺文件直接 SystemExit）。此前**这条链没有任何阶段重建它**：
    `cfg.publish` 2026-10-17 23:16 把皮肤表刷成 2871 行后，`skin_voice.json` 次日被 audio 档
    更新了，但 `skin_words.json` 还是 10-05 的（少 2 个皮肤键，`lingmin_alter` 语音包号
    还是旧的 701090，`sikula_h` 还是 202330）⇒ `verify_pipeline_e2e.py` 的
    「台词表重生成」判据红，而阶段机全绿（没有任何阶段读它、也就没人发现它过期）。
    放在建索引之前：索引要用新的词表；`gallery_index_diff_check` 已实测对
    「voiceText 类字段」有白名单，重建后仍然过（2026-10-21 用临时目录实跑验证）。
    """
    if 'derive' not in approved:
        return verdict('derive', True, '未签字 ⇒ 跳过，请 --approve derive')
    chg = [l.strip() for l in open(os.path.join(WORK, 'changed_paintings.txt'), encoding='utf-8')
           if l.strip()] if os.path.isfile(os.path.join(WORK, 'changed_paintings.txt')) else []
    old_idx = os.path.join(WORK, 'index.prev.json')
    if os.path.isfile(os.path.join(OUT, 'gallery_v2', 'index.json')):
        shutil.copy2(os.path.join(OUT, 'gallery_v2', 'index.json'), old_idx)
    # ═══ 2026-12-08 补：闸门必须拿到**改前/改后的 ship_meta**
    # 快照由 `st_meta` 在最开头无条件写好（`WORK/index.prev.meta.json`）——
    # 这里**只读、不覆盖**（覆盖会把它变成"改后"版本，判据又恒假，审核实测过）。
    old_meta_p = os.path.join(WORK, 'index.prev.meta.json')
    _meta_src = os.path.join(OUT, 'ship_meta.json')
    for s in chg:                                     # make_thumbs 存在即 skip ⇒ 必须先删
        for t in (f'{s}.webp', f'{s}_cg.webp'):
            p = os.path.join(OUT, 'gallery_v2', 'thumbs', t)
            if os.path.isfile(p):
                os.remove(p)
    run([PY, 'scripts/make_thumbs.py'], timeout=3600, echo=['完成'])
    rc_w, so_w, _ = run([PY, 'scripts/build_skin_words.py'], timeout=1800,
                        echo=['已写出', '正文字条', '产物'])
    # 该脚本失败时真会非零退出（缺 namecode 展开/表读不出都 SystemExit）；
    # 但"没打到「已写出」"同样不许算过——不然一个静默的空转就能让索引继续用旧词表。
    ok_w = rc_w == 0 and '已写出' in (so_w or '')
    words_note = '台词表已重建' if ok_w else f'台词表重建失败 rc={rc_w}'
    if not ok_w:
        tail = [l.strip()[:100] for l in (so_w or '').splitlines() if l.strip()][-2:]
        return verdict('derive', False,
                       f'{words_note}（{"; ".join(tail) or "没读到「已写出」行"}）'
                       ' ⇒ 索引会用旧词表，拒绝继续建索引')
    # 画廊索引读的是正式区 Output/Live2D；本轮模型只写临时区 ⇒ 建索引前先换入（带备份）。
    # 与 CG 的 Spine 同一个缺口：不换入，新模型永远进不了索引（2026-10-23 实测 2/3 缺）。
    mode, payload = scope_state(False)
    l2d_stems = stems_for('live2d', payload) if mode == 'ok' else []
    if l2d_stems:
        copied, replaced, skipped, failed, notes, bak = promote_staged('Live2D', l2d_stems)
        log(f'  Live2D 换入正式区：新增 {copied} · 替换 {replaced} · 相同跳过 {skipped} · 失败 {failed}'
            + (f' · 备份 {bak}' if replaced else ''))
        if failed:
            return verdict('derive', False, 'Live2D 换入失败：' + '；'.join(notes[:4]))

    # ═══ 2026-12-09 审核 H1 的配套：把 st_live2d 暂存区重建的 anim_state.json 换入正式区 ═══
    # ## 为什么必须有这一步
    # ```
    # st_live2d 现在把 anim_state.json 写到 WORK/anim_state.json（暂存区）
    # ⇒ 不换入的话，下一轮 live2d 又会读不到本轮的新数据（回到"滞后一轮"）
    # ⇒ 且正式区的 anim_state.json mtime 会永远停在旧日期
    # ```
    # ## 为什么放在 derive 而不是 swap-in
    # ```
    # swap-in 只处理立绘（painting_swap_in.py），不认单个 json
    # derive 是"派生产物落地"的阶段，anim_state 属于派生数据
    # ```
    _anim_staged = os.path.join(WORK, 'anim_state.json')
    if os.path.isfile(_anim_staged):
        _anim_dst = os.path.join(OUT, 'gallery_v2', 'anim_state.json')
        try:
            os.makedirs(os.path.dirname(_anim_dst), exist_ok=True)
            if os.path.isfile(_anim_dst):
                _bk = os.path.join(WORK, 'anim_state.json.bak')
                if not os.path.isfile(_bk):
                    shutil.copy2(_anim_dst, _bk)
            shutil.copy2(_anim_staged, _anim_dst)
            log('  anim_state.json 换入正式区（%.1f MB）'
                % (os.path.getsize(_anim_dst) / 1048576))
        except Exception as e:
            log('  ⚠️ anim_state.json 换入失败: %s（正式区仍是旧数据）' % str(e)[:100])
    else:
        log('  ⚠️ 暂存区无 anim_state.json ⇒ 正式区保持原样')
    rc, so, _ = run([PY, 'scripts/build_gallery_index.py'], timeout=1800, echo=['DONE'])
    new_idx = os.path.join(OUT, 'gallery_v2', 'index.json')
    # 闸门带上改前/改后 meta —— 不带则「随元数据变化」两条判据恒不生效（见上方说明）
    _gate_argv = [PY, 'scripts/diag/gallery_index_diff_check.py', old_idx, new_idx]
    if os.path.isfile(old_meta_p) and os.path.isfile(_meta_src):
        _gate_argv += ['--meta-old', old_meta_p, '--meta-new', _meta_src]
    else:
        log('  ⚠️ 缺 ship_meta（改前或改后）⇒ 闸门的「随元数据变化」判据不生效，'
            'story→ship 会按回退处理')
    rc2, so2, _ = run(_gate_argv,
                      echo=['PASS', 'FAIL', '差异']) if os.path.isfile(old_idx) else (2, '', '')
    run([PY, 'scripts/deploy_gallery.py'], timeout=300)
    rc3, so3, _ = run([PY, 'scripts/deploy_gallery.py', '--check'], timeout=120)
    return verdict('derive', rc == 0 and rc2 == 0 and rc3 == 0,
                   f'{words_note}；index 闸门 {"绿" if rc2 == 0 else "红"}；'
                   f'deploy --check {"4/4" if rc3 == 0 else "断链/漂移"}'
                   + (f'：{(so2.strip().splitlines() or ["?"])[-1][:70]}' if rc2 else ''))


def st_regress(approved):
    rc, so, se = run([PY, 'scripts/diag/wf16_regression.py', '--skip', 'hit_verify'],
                     timeout=7200, echo=['退出码', '汇总', '通过', '未通过', '不可达', '先起'])
    txt = so + se
    # 只报"有红"等于没报（2026-10-01 用户就是被这条卡住的：红的真因是 8777 画廊服务器没起，
    # 属于**前置环境缺失**，不是产物回归——两者的下一步完全不同）。
    env = [l.strip()[:120] for l in txt.splitlines()
           if any(k in l for k in ('不可达', '先起服务器', '连不上', '拒绝'))]
    bad = [l.strip()[:120] for l in txt.splitlines()
           if any(k in l for k in ('未通过', 'FAIL', '✗', '红'))]
    if rc and env:
        return verdict('regress', False, '前置环境没满足，不是产物回归：' + env[0]
                                       + ' ⇒ 先起画廊服务器（8777）再跑这一步')
    return verdict('regress', rc == 0,
                   'WF-16 五件（跳过 25 分钟全库 hit_verify）'
                   + ('全绿' if rc == 0 else '有红：' + ('；'.join(bad[:3]) or '见日志末尾')))



# ---------------------------------------------------------------- 驱动
STAGES = [
    Stage('preflight', '权威输入 / vendor / 依赖表在位性', 'read', lambda a, f: st_preflight(),
          'check_inputs×2 + fetch_gallery_vendor --check 退出码',
          step=1, writes='不写', est=2),
    Stage('pull', '模拟器拉新包', 'live', lambda a, f: st_pull(a),
          'diff 只读；sync --apply 写 files/',
          step=1, writes='未签字只写清单 · 签字 files/AssetBundles', est=45),
    Stage('cfg.decrypt', '解 scripts32/64（www 四模式）', 'staged', lambda a, f: st_cfg_decrypt(f, a),
          '自带四组 64 位已知明文比对 + UnityPy 复验 + 产物须比输入新',
          step=2, writes='.diag/sharecfg_re/*.full.ab', est=120),
    Stage('cfg.lua', '导出 774 张 lua 表 → JSON', 'staged', lambda a, f: st_cfg_lua(f, a),
          'lua_json ≥700 张 · 41 号三条判据（遍历到文件末/记录数/高字节）',
          step=2, writes='.diag/sharecfg_re/lua_json', est=180),
    Stage('cfg.disk', '解析 sharecfgdata 32 张表 + 报行数差分', 'staged', lambda a, f: st_cfg_disk(f, a),
          '32 张齐 · 皮肤表必须这一轮新解且有 painting/中文 · 行数增量写进 cfg_delta.json 供 meta 当期望值',
          step=2, writes='.diag/sharecfg_re/cfg_json* + .diag/pipeline/cfg_delta.json', est=420),
    Stage('cfg.publish', '发布 inputs/gamecfg（4 张表 + 台账）', 'live', lambda a, f: st_cfg_publish(a),
          '4 个发布脚本闸门全绿 + check_inputs gamecfg 绿',
          step=2, writes='未签字只跑 --check · 签字 inputs/gamecfg/*.json + MANIFEST.json', est=25),
    Stage('deps', '重生成官方依赖表', 'live', lambda a, f: st_deps(a),
          '新表须为旧表超集，丢包即拒',
          step=3, writes='未签字暂存 · 签字 Output/dependency_manifest.json', est=3),
    Stage('meta', '重建 ship_meta 元数据', 'live', lambda a, f: st_meta(a),
          'ship_meta_authority_diff 绿 · ⚠️ 预览须先换入',
          step=3, writes='未签字暂存 · 签字 Output/ship_meta.json'),
    Stage('bg', '背景图重导出（含新活动）', 'live', st_bg_export,
          'export_assets 汇总行「失败: 0」（退出码不可信）',
          step=3, writes='Output/Raw/{bg,commonbg,loadingbg,…}（无暂存通道）'),
    Stage('paintings', '静态立绘合成 → 临时区', 'staged', lambda a, f: st_paintings(f, a),
          '每批「完成N，失败M」汇总行（脚本恒 exit 0；缺汇总行=该批不算过）',
          step=3, writes='.diag/pipeline/Paintings_v2', rate=1.25, unit='张'),
    Stage('spine', 'Spine 提取 + parts.json → 临时区', 'staged', lambda a, f: st_spine(f, a),
          '每个目录都要有 parts.json + 批量退出码（失败即非零）',
          step=3, writes='.diag/pipeline/Spine_v2', rate=1.7, unit='个皮肤'),
    Stage('live2d', 'Live2D 还原 + motion → 临时区', 'staged', lambda a, f: st_live2d(f, a),
          '[SUMMARY] 收尾行 + texorder/tex_completeness 闸门',
          step=3, writes='.diag/pipeline/Live2D'),
    Stage('audio', 'CV 语音包解码 + 台词表', 'live', lambda a, f: st_audio(a),
          'cv_voice 退出码（非 0=致命前置/崩溃）+ 两道只读审计 + 降级台账',
          step=3, writes='Output/Audio（无暂存通道）'),
    Stage('bgm', 'BGM 补导（cue → FLAC → 索引）', 'live', st_bgm,
          'rebuild_bgm_library 退出码 + 缺 N 汇总行（两个子脚本失败也 exit 0）',
          step=3, writes='Output/Audio/BGM（无暂存通道）'),
    Stage('cg', 'Spine 全屏 CG 导出', 'live', lambda a, f: st_cg(f, a),
          '必须读到「完成N 跳过N 失败N」且失败=0',
          step=3, writes='Output/Spine_v2（先换入本轮 Spine，带备份）+ Output/gallery_v2/index.js + Output/CG_v2', rate=1.3, unit='张'),
    Stage('dorm3d', '3D 宿舍 room.glb + 角色 glb', 'live', lambda a, f: st_dorm3d(f, a),
          'GLB 头载荷判据：room nodes>=500 & meshes>=100；char images>=1 & skins>=1',
          step=3, writes='Output/gallery_v2/dorm3d/（room.glb + tianlangxing.glb + 5 sidecar + lightmaps/）',
          est=120),
    Stage('review', '出改前|改后总表 + 硬链扫描', 'read', lambda a, f: st_review(f),
          '只出表；看图是人工',
          step=4, writes='.diag/pipeline/*.png 对照表 + 两份清单'),
    Stage('swap-in', '备份换入 Paintings_v2', 'live', lambda a, f: st_swapin(a),
          'painting_swap_in 四道硬检查退出码',
          step=5, writes='Output/Paintings_v2（先备份到 Output/_OLD_bak/pipeline_<日期>/）'),
    Stage('l2d_configs', 'L2D 运行时配置派生（11 个）', 'live',
          lambda a, f: st_l2d_configs(a),
          '每个产物存在 + 大小达标 + JSON 可解析 + 顶层非空',
          step=4,
          writes='Output/gallery_v2（moc3_params / ship_l2d_shift / l2d_runtime_meta / '
                 'param_drawables / curve_nature / motion_curve_sets / motion_chain / '
                 'costume_params / ship_l2d_map / l2d_behavior / hitarea_order / touchareas）'),
    Stage('derive', '缩略图 / 台词表 / 索引 / 部署', 'live', lambda a, f: st_derive(a),
          'build_skin_words 退出码与「已写出」行 + gallery_index_diff_check 绿 + deploy --check 同 inode',
          step=5, writes='Output/Live2D（先换入本轮模型，带备份）+ Output/gallery_v2（含 skin_words.json 台词表）'),
    Stage('bg.meta', '背景元数据 bg_meta.json + 缩略图', 'live', lambda a, f: st_bg_meta(a),
          'bg_meta 条数>0 且 bg_thumbs 张数>0（含三重循环依赖打破）',
          step=3, writes='Output/gallery_v2/bg_meta.json + bg_thumbs/ + inputs/gamecfg/bg_char_flags.json + bg_root_labels.json',
          est=600),
    Stage('labels', '重建背景/音乐标签 + 漂移报告', 'live', st_labels,
          'rebuild_labels 退出码 + 新增词根/未命名清单',
          step=5, writes='Output/gallery_v2/{bg_meta,bgm}.json + inputs/gamecfg/bg_series_labels.json（签字后）'),
    Stage('regress', 'WF-16 回归（跳全库 hit_verify）', 'staged', lambda a, f: st_regress(a),
          '串行 runner 退出码',
          step=5, writes='不改产物', check=True),
]


def cmd_plan(full):
    fp = fingerprint()
    print(f'\n输入指纹: {fp}')
    mode, payload = scope_state(full, fp)
    if mode == 'full':
        scope = '**全量**（--full）——所有产物重算，Paintings/Spine/Live2D/CG/Audio 全部覆写'
    elif mode == 'ok':
        n_p = len(stems_for('painting', payload, main_only=True))
        n_s = len(stems_for('spinepainting', payload))
        n_l = len(stems_for('live2d', payload))
        scope = (f'增量：{len(payload)} 个变更源包 → 立绘 {n_p} 张 / Spine {n_s} 个皮肤 / '
                 f'Live2D {n_l} 个模型（没点到的不动）')
    else:
        scope = (f'⚠️ 范围不可用（{payload}）⇒ 第 2 步的导出阶段会**判红停下**，'
                 f'不会偷偷按全量跑。要收窄范围先跑第 1 步的 diff；要全量请命令行 --full')
    print(f'重跑范围: {scope}')
    print(f'\n{"步骤":6s} {"阶段":11s} {"档":7s} 干什么 / 判据')
    print('-' * 100)
    for n, (t, d) in STEPS.items():
        print(f'{n} {t} — {d}')
        for s in STAGES:
            if s.step == n:
                print(f'       {s.key:11s} {s.tier:7s} {s.title}')
                print(f'       {"":11s} {"":7s} 判据: {s.judge_desc}')
                if s.writes:
                    print(f'       {"":11s} {"":7s} 写到: {s.writes}')
    orphan = [s.key for s in STAGES if s.step not in STEPS]
    if orphan:
        print(f'\n⚠️ 未归组阶段（新加了阶段但没给 step）: {", ".join(orphan)}')
    live = [s.key for s in STAGES if s.live]
    print(f'\n要签字的 live 档: {", ".join(live)}')
    print('  py -3 scripts/update_pipeline.py --approve ' + ' '.join(live[:1]) + '   # 逐个点名')
    return 0


def fmt_dur(sec):
    sec = int(round(sec or 0))
    if sec < 60:
        return f'{sec} 秒'
    m, s = divmod(sec, 60)
    if m < 60:
        return f'{m} 分 {s:02d} 秒'
    return f'{m // 60} 小时 {m % 60} 分'


# 各阶段"本次要处理多少个单位"从哪来（给预计耗时用）：key → (源包顶层目录, 只要主皮肤)
SCOPE_UNIT = {'paintings': ('painting', True), 'spine': ('spinepainting', False),
              'cg': ('spinepainting', False), 'live2d': ('live2d', False)}


def stage_units(s, full, fp=None):
    """→ 本次范围里这一步要处理多少个单位；None = 全量或这一步不吃范围。"""
    top = SCOPE_UNIT.get(s.key)
    if not top:
        return None
    mode, payload = scope_state(full, fp)
    if mode != 'ok':
        return None
    return len(stems_for(top[0], payload, main_only=top[1]))


def save_state(st):
    """原子落盘阶段缓存。读端（控制台）每 8 秒轮询一次，直接 open(...,'w') 会先截断
    再写：正好撞上就是半截 JSON ⇒ 面板把整块结论当空，五步全显示 0/N。
    2026-10-23 用户截图里"卡片 0/9、进度台 8/9"同屏就是这一类（进度台读日志，不受影响）。
    Windows 上目标文件可能正被读端短暂持有，os.replace 会 PermissionError ⇒ 重试。"""
    tmp = STATE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    for i in range(20):
        try:
            os.replace(tmp, STATE)
            return
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.05)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', action='store_true', help='只读：打印阶段表与影响面，不跑任何东西')
    ap.add_argument('--approve', nargs='*', default=[], help='点名放行的 live 阶段')
    ap.add_argument('--full', action='store_true', help='全量重跑（默认只跑 detect 出来的增量）')
    ap.add_argument('--only', default='', help='只跑这些阶段（逗号分隔，按声明顺序）')
    ap.add_argument('--force', action='store_true', help='忽略"本指纹已完成"缓存，staged 阶段重跑')
    a = ap.parse_args()

    if a.full and not SAFE_UPDATE_SCOPE_READY:
        log('安全更新范围尚未接入，暂不允许 --full。')
        return 2
    if a.plan:
        return cmd_plan(a.full)

    want = {x.strip() for x in a.only.split(',') if x.strip()}
    if not update_request_allowed(want, full=a.full):
        log('安全更新范围与备份尚未接入：旧范围仅作历史保留，暂不允许运行更新/导出阶段。')
        return 2
    if not SAFE_UPDATE_SCOPE_READY and want == {'preflight'}:
        return st_preflight_readonly()

    if a.full:
        n = sum(len(f) for _, _, f in os.walk(os.path.join(AB, 'painting')))
        print(f'--full：将重跑全部产物（源包 painting/ 下 {n} 个文件），'
              f'按 WF-15 记录全量耗时以**数十小时**计。')
        if input('确认请输入 FULL：').strip() != 'FULL':
            print('已取消。'); return 1

    os.makedirs(WORK, exist_ok=True)
    flags = set(a.approve) | ({'force'} if a.force else set())
    fp = fingerprint()
    sc = scope_stamp()      # 结论的第二枚章：范围清单的身份
    st = json.load(open(STATE, encoding='utf-8')) if os.path.isfile(STATE) else {}
    if bundles_of(st.get('fingerprint')) != bundles_of(fp):
        # 换了一批源包 ⇒ 保守地全部重判（这是"大事件"，不该只挑几个阶段）。
        # ⚠️ 只比 `bundles=`，不比 `deps=`：deps 是本管线 `deps` 阶段自己换入的产物，
        #    把它算成"新批"会让下一轮开头就把 preflight/pull/cfg.* 的结论整份清掉
        #    （2026-10-23 实测：重导跑到 8/9，界面却把待办指回第 1 步）。
        #    deps 变化该作废哪些阶段，交给下面 `rejudge_state()` 的逐阶段指纹判。
        log(f'源包数变了（{bundles_of(st.get("fingerprint"))} → {bundles_of(fp)}），旧状态作废，全部重判')
        st = {'fingerprint': fp, 'done': {}, 'verdict': {}}
    else:
        # 源包没变：逐阶段重判（可能是配置表刷新了，也可能指纹算法本身改过 ——
        # 2026-10-17 §157 加 `cfg=` 那次，盘上状态是按老规则盖章的，
        # 不这么过滤就会把刚跑完 12 分钟的 cfg.* 一起清掉）。
        st, keep, drop = rejudge_state(st, fp)
        if drop:
            log(f'配置表刷新/指纹规则更新 ⇒ 保留 {len(keep)} 项，'
                f'作废 {len(drop)} 项（该重跑）：{", ".join(sorted(set(drop))[:8])}'
                f'{" …" if len(set(drop)) > 8 else ""}')
    st.setdefault('done', {})

    plan = [x for x in STAGES if not want or x.key in want]
    T0 = time.time()
    for i, s in enumerate(plan, 1):
        # read 档**永不缓存**：preflight / review 这类安全检查缓存下来 = 从此不再检查，
        # 正是本项目最怕的静默失效。要重跑 staged 档用 --force。
        # 验收类阶段**永不缓存**：它缓存下来 = 换入之后不再复查，报的还是上一轮的绿。
        # （2026-10-01 实测：swap-in 换入 12 张后 regress 被 `done` 缓存跳过，
        #  范围章与指纹章都没变——变的是**正式区内容**，而那正是 regress 要验的东西。）
        cacheable = s.tier == 'staged' and 'force' not in flags and not s.check
        # 跳过缓存也必须认**范围清单的身份**：清单换过（被冲空又复原也算），上一批记的
        # "paintings 已完成"就是假的 —— 那会让这一次真的跳过 179 张不重导。
        d0 = st['done'].get(s.key, {})
        # 没盖章的旧条目一律不算这轮的：失效方向必须是"多跑一次"，不能是"少跑一次"。
        if cacheable and d0.get('fingerprint') == stage_fp(s) and d0.get('scope') == sc:
            log(f'⏭  {s.key} 本指纹下已完成（{st["done"][s.key].get("detail", "")[:60]}），跳过；'
                f'要重跑请加 --force')
            RESULTS[s.key] = st['done'][s.key]
            continue
        # ⚠️ `== {key}` 的先后顺序不能动：面板进度台按 `== (\S+)` 认"现在在跑哪个阶段"。
        units = stage_units(s, a.full)
        sec, why = s.eta(units)
        gate = '⚠️ live 需签字' if s.live and s.key not in a.approve else s.tier
        log(f'== {s.key} —— {s.title} [{i}/{len(plan)}] [{gate}]  '
            + (f'范围 {units} 项 · ' if units is not None else '')
            + (f'预计 ~{fmt_dur(sec)}（{why}）' if sec else f'预计耗时：{why}'))
        t1 = time.time()
        try:
            s.fn(set(a.approve), a.full)
        except Exception as e:
            verdict(s.key, False, f'阶段自身抛异常 {type(e).__name__}: {e}')
        log(f'  ⏱ {s.key} 实际用了 {fmt_dur(time.time() - t1)}，整轮已用 {fmt_dur(time.time() - T0)}')
        # ⚠️ 盖章用**这一阶段跑完那一刻的**指纹，不是本轮开始时算的那份（`fp`）：
        #    `pull` / `cfg.publish` / `deps` 会在跑的过程中改写输入（源包数 / 配置表 / 依赖表），
        #    起点指纹盖下去，下一轮 `rejudge_state()` 与面板 `/api/state` 按逐阶段指纹比较时
        #    会把**刚跑完的结论全部作废**（2026-10-21 实测：20 条 verdict 全清）。
        #    代价是每阶段多一次 walk（约 0.25 秒），相对整轮耗时可以忽略。
        cur_fp = stage_fp(s)
        # ⚠️ 只缓存**判绿**的暂存阶段当"已完成"：把失败也记成已完成，下次跑到这里会被直接跳过，
        #    等于一条永远不再复查的流水线 —— 正是本项目最怕的那类静默失效。
        if RESULTS[s.key]['ok'] and s.tier == 'staged':
            st['done'][s.key] = dict(RESULTS[s.key], fingerprint=cur_fp, scope=sc)
        else:
            st['done'].pop(s.key, None)
        # verdict 是另一件事：**给界面看的"上次结论"**，13 个阶段全都记。
        # 以前只有 done 那 4 个能被界面读到，其余一律显示"未跑"，看着像整条线没跑过。
        # 它不参与任何跳过判断。但每条都要盖上"哪批输入 + 哪份范围"两枚章，否则界面会拿
        # 上一批的绿涂到这一批上（§74 那条假绿灯就是这么来的）。盖章口径必须与读取端
        # （`rejudge_state` / 面板的 `stage_fp_by_key`）**逐阶段**一致，不能拿整条 `fp`。
        st.setdefault('verdict', {})[s.key] = dict(RESULTS[s.key], fingerprint=cur_fp, scope=sc)
        st['scope'] = sc
        # 顶层指纹推进到**跑完这一刻**的值（不是本轮起点的 `fp`）：pull/deps/cfg.publish
        # 会在跑的过程中改写输入，停在起点值会让下一轮开头判"换了输入"并清空全部结论。
        st['fingerprint'] = fingerprint()
        save_state(st)
        if not RESULTS[s.key]['ok']:
            log(f'!! {s.key} 判红 ⇒ 停在这里，不往下跑（红着继续只会把错的换进去）')
            break

    print('\n===== 汇总 =====')
    print(f'  整轮用时 {fmt_dur(time.time() - T0)}')
    for s in STAGES:
        r = RESULTS.get(s.key)
        mark = '—' if not r else ('✅' if r['ok'] else '❌')
        print(f'  {mark} {s.key:11s} {(r or {}).get("detail", "未跑")[:96]}')
    blocked = [s.key for s in STAGES if s.live and s.key not in a.approve and s.key in RESULTS]
    if blocked:
        print(f'\n未签字而跳过的 live 档: {", ".join(blocked)}')
        print(f'  看过 review 的对照表后：py -3 scripts/update_pipeline.py --approve '
              f'{" ".join(blocked[:3])}')
    return 0 if all(r['ok'] for r in RESULTS.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
