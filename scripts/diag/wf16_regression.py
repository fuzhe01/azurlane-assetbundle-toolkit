# -*- coding: utf-8 -*-
"""WF-16 回归六件套串行跑完并汇总退出码。

为什么要有这个 runner（而不是人在终端一条条敲）：
1. 六件里有五件是 CDP 探针，`PORT` 与 `--user-data-dir` 目前写死且**各不相同**，
   并发跑会静默附着到同一个浏览器上，症状是"整条数据统一偏移一位"的假红灯
   （见 PROJECT_STATUS §6 第 19/20 条）。串行是唯一安全的形态。
2. 第 5 件 `hit_verify` 全库约 25 分钟，按 AGENTS.md 必须走**完全脱离宿主**的进程，
   不能挂在会话里等；这个脚本配 `run_detached.py` 起即可。
3. 退出码要逐件落进日志。⚠️ 绝不写 `... | tail -25`：`tail` 会吞掉中间明细，
   而且 `$?` 取的是 tail 的退出码——本轮之前就是这么把一个 WIRING=2 读成 EXIT=0 的。

  py -3 scripts/diag/run_detached.py --log .diag/_wf16.log -- \
      py -3 scripts/diag/wf16_regression.py
  # 只跑前四件 + 第六件（跳过 25 分钟的全库 hit_verify）：
  py -3 scripts/diag/wf16_regression.py --skip hit_verify

端口不写死（2026-10-27）：本项目画廊在 **8778**（docroot D:\\azur\\Output），
而 8777 上很可能是**另一份画廊**（旧机拷贝的全库，docroot 另一个 Output）。
在 8777 上跑本项目的回归会拿别的数据验出假 PASS（hit_verify 甚至会把 269 皮肤判通过）。
所以统一由 GALLERY_PORT 指定端口，并把同一台服务器的 GALLERY_URL / GALLERY_BASE
注入给每个探针；两者不一致时直接拒跑，避免"预检连 A、探针连 B"。
"""
import sys, os, subprocess, time, argparse

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))

# 本地官方参考库（262 个模型，本项目 5 个模型 5/5 齐全）。在线 static.l2d.su 对本项目
# **整站零覆盖**（根站 403 / 连试 10 个模型名全 404，2026-10-27 实测），所以第 1 件真比对
# 只能指向这里。注意两点：① 空格必须 %20；② 这份是**有损降级版**（见 §147：官方导出器
# 把三段以上贝塞尔降级成线性，平均偏差比我们的产物大 109 万倍），它只当"可比对物源"，
# 不当真值——真值裁决走 l2d_poly_truth_verdict.py。
LOCAL_REF_BASE = os.environ.get(
    'L2D_REF_BASE_LOCAL',
    'file:///D:/Azur%20Lane%20Assets/Output/Live2D')

# (标签, 命令, 是否可跳过) —— 顺序即 WF-16 里写死的顺序
STEPS = [
    ('1 l2d_ref_diff 抽样', ['l2d_ref_diff.py', 'antu_2', '--clips',
                             'idle,touch_head,touch_body,touch_special'], False),
    ('2 坐标系取证',       ['l2d_coord_forensics.py', 'aersasi_3'], False),
    ('3 检查器验收',       ['l2d_inspector_verify.py', 'aersasi_3'], False),
    ('4 交互五项',         ['interact_verify.py'], False),
    ('5 全量按部位点击',   ['hit_verify.py'], True),
    ('6 台词与全局开关',   ['talk_verify.py', '--shots'], False),
    # 🔴 2026-11-05 新增（用户要求）：**机制全局性护栏**
    # 为什么放在 WF-16 里：用户明确要求「此前以及以后所有对 ougen_8 的修改都要提高到全局」，
    # 靠记性守不住（历史上 §264 就因为「全局钉 Param352」把呼吸层粘住）。
    # 本步检查四件事：① 代码里是否按模型名分支 ② 四张机制表是否为空
    #               ③ STATE_TOGGLES 手写条目是否只改显示层 ④ 机制读取是否无条件
    ('7 机制全局性护栏',   ['check_global_mechanisms.py'], False),
    # 🔴 2026-11-05 新增：**真源 port 覆盖率 + 画廊独有机制保护**
    # 用户裁定「严格对齐真源机制层，但保留画廊更好的机制」。
    # 本步做两件事（都是硬判据）：
    #   ① 打印机制层覆盖率（已 port / 待 port / skip），让「还差什么」永远可见
    #   ② 校验 25 个探针出口 + 9 张配置表是否存在 —— **对齐真源时不许误删画廊机制**
    # ⚠️ 本步**不因覆盖率低而判红**：覆盖率是进度指标，不是质量闸门。
    #    但**画廊机制缺失**必须判红（那是回归）。
    ('8 真源覆盖率+画廊机制保护', ['build_port_manifest.py', '--check-keep'], False),
    # 🔴 2026-11-06（§299）新增三步：**把「功能验收」也拉进回归**
    #
    # ## 为什么必须加（§298 审计的核心批评）
    # 此前 WF-16 只跑 6 个「老」脚本，而最近几轮 port 的机制
    # （type=7 监听事件链 / isApplyStopDrag / 像素可见性）的验收脚本
    # **一个都不在回归里** ⇒ 闸门做得再好也没人跑。
    # ## 这三步都已完成**闸门化**（`assertkit.Assert`，失败 exit 1）
    # ```
    #   9  像素级：type=7 监听事件 → 参数写入 → opacity 变化
    #  10  stopDrag：拖动中播动作 ⇒ 拖动被收尾（含"不播动作则不动"的对照）
    #  11  state_sets：目标参数名必须 = e.param（含"动作名不许混进 pins"的阴性）
    # ```
    # ⚠️ 三步都用**动态挑样本**（不写死模型/动作名）——
    #    §298 的教训：写死 `idle9` 而该模型只有 `idle`/`touch_idle1`，
    #    导致 `play` 返回 false、收尾根本没执行，阳性必红，而旧版"打印器"掩盖了一整轮。
    ('9 像素级·监听事件链',   ['verify_visible_assert.py'], False),
    ('10 拖动收尾·stopDrag',  ['verify_stopdrag_pos.py'], False),
    ('11 state_sets 目标参数', ['verify_truth_param.py'], False),
    # 🔴 2026-11-06（§300）新增：`main_N → main_3` 回退（真源 `checkActionProfile`）
    #   264/264 模型有 main_3；34 个皮肤缺 main_4/5/6 ⇒ 会走回退。
    #   判据含**阴性**：非 main_ 前缀的不存在组必须仍 return false（回退不许吞掉真缺口）。
    ('12 main_N→main_3 回退', ['verify_main_fallback.py'], False),
    # 🔴 2026-11-06（§301）新增：圆盘拖动（真源 `updateCircleDrag`）
    #   数据全库 **1 行**（`bisimai_4`/`TouchDrag6`），此前 `kind=none` ⇒ 完全无交互。
    #   判据含 4 方向角的**纯函数对照**（0°/90°/180°/270° ⇒ span 的 0/0.25/0.5/0.75）。
    ('13 圆盘拖动·circle', ['verify_circle_drag.py'], False),
    # 🔴 2026-11-06（§302）新增：存档清除（真源 `ClearLive2dSave`）
    #   本页此前**没有任何 `removeItem`** ⇒ 用户拖错后无恢复入口。
    #   ⚠️ 判据覆盖「产生存档 → 清除 → 验证」完整流程（§285）：
    #      必须先注入拖动 + **发 pointerup**（存档只在松手时写一次）才有区分力。
    ('14 存档清除·ClearLive2dSave', ['verify_clear_save.py'], False),
    # 🔴 2026-11-06（§303）新增：**用户报的第 2 条**「心形不该被固定」
    #   ↑ 这条是用户实测报的缺陷，不是我自己找的 —— 必须进回归防复发。
    #   判据：① 基线 pin=null ② 播放中第一采样点不是终值（要能看到渐显）
    #        ③ 播完 ≠ 终值（不永久钉死）④ touch_idle24 的 pin=0 且播完趋向 0
    #   ⚠️ 关键判据是「**播放中必须出现 (0,span) 的中间值**」——
    #      这是「不该被固定」的可观测定义：固定住就不会有中间值。
    ('15 心形不被固定·曲线优先', ['verify_heart_not_pinned.py'], False),
        # S451 阶段2「封 core」判据 3：白名单外直写点必须为 0（静态审计，不起浏览器）
        ('16 封 core·白名单', ['verify_core_whitelist.py'], False),
        # S451 阴性对照：向正本注入一个违规直写，审计必须判红并点名，然后还原
        ('17 封 core·阴性对照', ['negctl_core_whitelist.py'], False),
        # S458 阶段1.3：Additive/Multiply 等价性守护
        # 数据事实：mode=2 共 195 行、start_value 全部为 0 ⇒ Add 与 Override 逐位相同
        # 一旦数据出现非 0 start_value，本步骤立刻报失效 ⇒ 那时必须真正执行叠加
        ('18 阶段1.3·叠加等价', ['verify_blend_equivalence.py'], False),
        # S466b 初始化 Override 端到端：4 行 start_value（1/1/2/180）必须真的被应用
        ('19 初始化 Override·start_value', ['verify_init_override.py'], False),
        # 🔴 2026-11-13（G2）新增：**type=1 的「按住累积 time 秒」**
        #   用户报「feiteliekaer_4 判定区无效」→ 排查确认 `at.time` 是 75 行 / 37 模型
        #   的核心机制，而页面此前简化成「一点就播」；更隐蔽的是 `__l2ActionFor` 出口
        #   **根本没带 `time`**（与 S915 `ignore_action` 完全同类的坑）。
        #   判据四条：T1 出口带 time / T2 按住不足不播（阴性）/ T3 按足则播（阳性）
        #            / T4 参数未到位时按再久也不播（防"只要按住就播"的退化实现）。
        #   ⚠️ 走只读出口 `__l2Type1Judge`（与产品共用同一个 `_type1Judge` 纯函数）：
        #      实测 `__L2_SCREENOF` / `__l2LocalHitAll` 给的屏幕坐标点不中判定区
        #      （CDP 鼠标事件与 DOM PointerEvent 都试过），那是探针层的坐标缺陷，
        #      与 type=1 语义无关，单独记录。
        ('20 type=1 按住累积 time', ['verify_type1_hold_time.py'], False),
        # 🔴 2026-11-13（G8 = type=3）新增两步：**DRAG_DOWN_ACTION 的 action_list**
        #   ## 真源（live2ddrag.lua）
        #   ```
        #   :16-18   uv0 = { DRAG_DOWN_ACTION }              -- 只含 type=3
        #   :242-250 startDrag: if type in uv0 then actionListIndex = 1 end
        #            ⇒ **每次按下回第 1 格**（不是"跨点击保留"）
        #   :1049    if slot3 <= now - mouseInputDownTime and not playing then 播当前格
        #   :1064        mouseInputDownTime = now             ⇒ 按住可连播多格
        #   :990-996 slot3 = actionTrigger.time 优先，action_list[i].time 兜底
        #   :1066    at.last 特例：松手跳末格
        #   :1074    else 松手不播
        #   ```
        #   ## 本轮踩过的坑（都被判据补上了）
        #   ① 初版做成"索引跨点击保留"⇒ 连点两次播 1、2；游戏是 1、1（**语义做反**）
        #   ② 漏顶层 `at.time` 优先 ⇒ xiafei_4 的 4 行门槛恒 0
        #   ③ 初版判据没测"第二次按下又从第 1 格起"，样本筛选还把 ② 的 4 行排除
        #   ## 判据
        #   第 21 步动态 5/5：L1 出口 / L2 门槛阴性 / L3 阳性 / **L4 第二次按下回第 1 格**
        #                     / L5 顶层 time 优先
        #   第 22 步静态 9/9：全部**语句形态断言**（初版只数标识符，把写入换成注释仍 PASS）
        #   ⚠️ 编号：本轮做的 type=3 记作 **G8**；G3 保留给 `relation.xy(type=4)`，避免撞号
        ('21 G8 type=3 按下重置+按住连播', ['verify_type3_action_list_ring.py'], False),
        ('22 G8 type=3 静态审计', ['verify_type3_no_batch_play.py'], False),
        # 🔴 2026-11-13（G4）新增：**`reset_index_action`**（全库 7 行 / 3 模型）
        #   真源 `live2ddrag.lua:1373-1377`：指定动作开始播放 ⇒ 该行 actionListIndex 重置为 1。
        #   ## 关键细节（容易做错，本轮实测两次才正）
        #   真源里 `actionListIndex` 是**一个**索引，被三处共用：
        #     :446 (type=3 的 action_list) / :855 (type=6 的 relation.map) / :1376 (reset)
        #   而页面拆成两个：`actionListIdx`(type=3) + `clickChainIndex`(type=6)
        #   ⇒ 必须**两个都重置**；7 行里 3 行是 type=6，只重置一个等于一条都不生效。
        #   ## 判据
        #   R1 出口可用 / R2 正向（推到非0后重置为0, n>=1）
        #   / R3 反向（不在列表的动作 n==0 且索引不变，**前置须重新推到非0**）
        #   / R4 前置（0→0 看不出重置，必须先推到非0）
        ('23 reset_index_action', ['verify_reset_index_action.py'], False),
]


def server_forensics(port=8777):
    """半死判红时从进程外部量一次现场。

    为什么要这个：这个状态**罕见且复现不可靠**（09-29 那次之后原样重跑全库就没再犯），
    与其花半小时赌一次复现，不如让它下次发生时自己交代。三个量足以区分剩下的候选：
      threads/handles 暴涨   → 就是 stderr 楔死那条已证机制（见 _gallery_server.py 的 handle_error）
      进程根本不在           → 静默死掉（另一条已知形态）
      threads/handles 正常   → 两个已知机制都不是，还得另找
    """
    ps = ('$l=Get-NetTCPConnection -LocalPort %d -State Listen -ErrorAction SilentlyContinue|'
          'Select-Object -First 1 -ExpandProperty OwningProcess;'
          'if(-not $l){Write-Output "listener=none";exit}'
          '$p=Get-Process -Id $l -ErrorAction SilentlyContinue;'
          'if(-not $p){Write-Output "pid=$l gone";exit}'
          '$c=Get-CimInstance Win32_Process -Filter "ProcessId=$l";'
          '$pp=Get-Process -Id $c.ParentProcessId -ErrorAction SilentlyContinue;'
          'Write-Output ("pid={0} threads={1} handles={2} parentAlive={3} parent={4}"'
          ' -f $l,$p.Threads.Count,$p.HandleCount,[bool]$pp,$c.ParentProcessId)') % port
    # ⚠️ 这里必须用 Write-Output：PowerShell 里没有 `print` 这个命令，
    #    写成 print 会得到一句莫名其妙的「无法初始化设备 PRN」。
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=30)
        return (r.stdout or '').strip() or f'(无输出 rc={r.returncode} {(r.stderr or "")[:120]})'
    except Exception as e:
        return f'(取证本身失败：{type(e).__name__}: {e})'


def server_precheck(port=8777):
    """确认服务器能**真吐出字节**，不只是连得上。

    8777 静默死掉时，探针照样能截出"空白页"并逐条打印文件名。
    2026-09-29 全库跑就撞上过一次"半死"：连接照收、每个请求返回 0 字节，
    于是 hit_verify 把每个皮肤都判成 "GALLERY is not defined"，白跑 20 分钟。

    ⚠️ 机制只证到一半：已证死的是「stderr 是慢消费者时，每次客户端取消永久泄漏一个
       handler 线程 + 7 个句柄」（2600 次 ⇒ 线程 5→2605；已在 _gallery_server.py 堵掉），
       但 2600 次泄漏时正常请求仍能 5ms 拿到 858KB —— **没量到"整站 0 字节"的拐点**，
       所以不能声称它就是 09-29 那次的成因。判红时顺手把现场打出来，留给下次定性。
    """
    import urllib.request
    # 阈值只判「真吐出字节、不是错误页」。⚠️ 别按旧机全库画廊的文件大小写死：
    # 那边 index.js 是 200KB 级打包件，本项目 index.js 才 2953B（index.html 才是大件 263199B），
    # 照抄 200000 会把本项目判成「服务器半死」（2026-10-27 实测撞上）。
    for path, min_bytes in (('gallery_v2/index.html', 10000), ('gallery_v2/index.js', 500)):
        t0 = time.time()
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/{path}', timeout=15) as r:
                got = len(r.read())
        except Exception as e:
            raise SystemExit(f'! {port} 上的画廊服务器不可达（{path}：{e}）——先起服务器再跑回归\n'
                             f'  现场: {server_forensics(port)}')
        if got < min_bytes:
            raise SystemExit(f'! 服务器半死：{path} 只返回 {got}B（应 ≥{min_bytes}B），'
                             f'耗时 {(time.time()-t0)*1000:.0f}ms。重启它再跑，别把这判成产品缺陷\n'
                             f'  现场: {server_forensics(port)}\n'
                             f'  起服务器: py -3 scripts/diag/run_detached.py --log '
                             f'.diag/gallery_server.log -- py -3 scripts/diag/serve_gallery_{port}.py')
        print(f'预检: {path} {got}B / {(time.time()-t0)*1000:.0f}ms')
    # 反向证据：拿一个必定不存在的路径，服务器必须回 404 而不是 200 空壳
    try:
        urllib.request.urlopen(f'http://127.0.0.1:{port}/gallery_v2/__nope__.html', timeout=10)
        raise SystemExit(f'! {port} 上不存在 __nope__.html 却回 200 —— 这是兜底页冒充，'
                         f'很可能 docroot 不在本项目目录')
    except SystemExit:
        raise
    except Exception:
        pass
    print(f'预检通过：{port} 上的服务器能真吐出 index.js / index.html，且 404 为真 404')

    # docroot 身份核对：服务器吐出的 index.json 必须与本项目盘上那份逐字节相同。
    # 这是「跑错画廊」的最后一道闸 —— 8777 上就是另一份画廊，光看 HTTP 200 分不出来。
    local = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
    if os.path.isfile(local):
        with open(local, 'rb') as f:
            want = f.read()
        with urllib.request.urlopen(
                f'http://127.0.0.1:{port}/gallery_v2/index.json', timeout=15) as r:
            got = r.read()
        if got != want:
            raise SystemExit(
                f'! {port} 的 docroot 不是本项目：gallery_v2/index.json 盘上 {len(want)}B / '
                f'服务器 {len(got)}B{"，内容不同" if len(got) == len(want) else ""}。\n'
                f'  这台服务器跑的是别的画廊，在它上面 PASS 不证明本项目生效。\n'
                f'  本项目端口 8778：py -3 scripts/diag/serve_gallery_8778.py')
        print(f'docroot 核对: index.json 与本项目盘上逐字节相同（{len(want)}B）')


def _ensure_server(port):
    """S750 确保 8778 有服务器；没有就**在本进程内**拉起 serve_robust.py。

    ## 为什么必须本进程内（S749 实测）
    ```
    Start-Process 启动的服务器 ⇒ 跑 WF-16 时"又退出"且 stderr 空
    ⇒ 被父进程生命周期带走（PowerShell 退出 ⇒ 附着子进程被终止）
    ⇒ 改为本进程 Popen（同生命周期）⇒ 不会被带走
    ```
    返回 (proc_or_None, url_ok)
    """
    import socket as _sock
    import time as _t
    import urllib.request as _url

    def _alive():
        try:
            with _sock.create_connection(('127.0.0.1', port), timeout=2):
                pass
            _url.urlopen('http://127.0.0.1:%d/gallery_v2/index.html' % port,
                         timeout=5).read(64)
            return True
        except Exception:
            return False

    if _alive():
        return None, True

    # ═══ 🔴 S758 改为**纯探测**：不自己启动（根因见下）═══
    # ## 死因确认（S757 实测，日志 121 行 / 多个 PID）
    # ```
    # 服务器被**反复杀死并重建**，但日志里**没有** `serve_forever-err`
    # ⇒ 不是异常退出 ⇒ **内核级杀死**
    # ```
    # ## 根因（AGENTS.md 已写明，`chrome_tree` 的兜底）
    # ```
    # `CreateJobObjectW` + `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`
    # + `AssignProcessToJobObject`（不要求是 job 的创建子进程）
    # ⇒ 父进程一死 ⇒ 内核关闭 job 最后一个句柄 ⇒ **job 内所有进程被杀光**
    # ⇒ 我的服务器被 assign 进探针的 job ⇒ 探针退出时被杀
    # ⇒ DETACHED **不阻止**（它只脱离进程树/控制台，不脱离 **Job**）
    # ⇒ `CREATE_BREAKAWAY_FROM_JOB` 本机被拒（AGENTS.md：WinError 5）
    # ```
    # ## 而"手动/外层启动"可行（S756 已验证）
    # ```
    # `python -c "subprocess.Popen(...)"` 外层 python **立即退出**
    # ⇒ 服务器成**孤儿**、没被 assign 进任何 job
    # ⇒ 实测活了 **65 次心跳（~325s）**，跑完前 8 步 rc=0 ✅
    # ```
    # ## ⇒ 所以这里只探测，不启动；启动交给 start_server_once.py
    # ═══ 🔴 S769 不可达 ⇒ **主动拉起**（不是只报错）═══
    # ## 决定性发现（审核逐行读源码）
    # `_ensure_server` 原先**只在 main 开头被调用 1 次**
    # ⇒ 服务器中途死 ⇒ 后续 18 步全部 chrome-error ⇒ 这就是"神秘中断"的放大器
    # ## 为什么调 start_server_once（而不是本进程 Popen）
    # S757 实测：本进程内 Popen 的服务器会被 kill_tree（taskkill /T）连带杀
    _here = os.path.dirname(os.path.abspath(__file__))
    _ss = os.path.join(_here, 'start_server_once.py')
    if os.path.isfile(_ss):
        try:
            subprocess.run([sys.executable, _ss, str(port)], cwd=ROOT,
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=60,
                           creationflags=0x08000000)
        except Exception as e:
            print('[S769] start_server_once 失败: %s' % str(e)[:80], flush=True)
        for _ in range(15):
            _t.sleep(0.4)
            if _alive():
                print('[S769] 服务器不可达 ⇒ 已用 start_server_once 拉起'
                      '（端口 %d）' % port, flush=True)
                return None, True
    print('[S769] ⚠️ 服务器仍不可达（端口 %d）⇒ 本步应记 rc=2 而非回归' % port,
          flush=True)
    return None, False


def _reap_stale_chrome():
    """S746 清掉所有 .diag 下的残留 Chrome（不同 profile 也要清，否则内存累积）。

    背景（S745 实测）：服务器已是多线程 ⇒ 中断根因是**可用内存仅约 2.7GB**
    而 19 步各用不同 profile ⇒ 旧实例不被互相清理 ⇒ 累积到第 9 步就崩。
    """
    try:
        _ps = (
            "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -match 'diag' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", _ps],
                       capture_output=True, timeout=60,
                       creationflags=0x08000000)
    except Exception:
        pass


def main():
    # ═══ 🔴 S750 确保服务器活着（**必须在任何服务器检查之前**）═══
    # 依据（S749）：Start-Process 启的服务器跑 WF-16 时"又退出"且 stderr 空
    #   ⇒ 被父进程生命周期带走 ⇒ 改本进程 Popen（同生命周期）
    # ⚠️ 位置必须最靠前：原先插在 check_server 之后 ⇒ 检查先失败并 SystemExit
    try:
        import argparse as _ap
        _port_guess = 8778
        for _i, _s in enumerate(sys.argv):
            if _s == '--port' and _i + 1 < len(sys.argv):
                _port_guess = int(sys.argv[_i + 1])
        _srv_proc, _srv_ok = _ensure_server(_port_guess)
        if not _srv_ok:
            print('[S750] ⚠️ 服务器未能就绪', flush=True)
    except Exception as _e:
        print('[S750] 服务器确保失败: %s' % str(_e)[:80], flush=True)

    ap = argparse.ArgumentParser()
    ap.add_argument('--skip', default='', help='逗号分隔的标签关键字，如 hit_verify')
    ap.add_argument('--only', default='', help='S747 只跑匹配该关键字的步骤（分段跑用，低内存环境）')
    ap.add_argument('--full-ref', action='store_true',
                    help='第 1 件改成 --all 全量比对（只改前端视觉时不必，动过 motion 数据才要）')
    ap.add_argument('--precheck-only', action='store_true',
                    help='只跑服务器预检就退出（40 分钟的六件套之前先花 1 秒确认不白跑）')
    ap.add_argument('--port', type=int, default=int(os.environ.get('GALLERY_PORT', '8777')),
                    help='画廊服务器端口（本项目 8778；默认读 GALLERY_PORT，再退 8777）')
    a = ap.parse_args()
    skips = [s.strip() for s in a.skip.split(',') if s.strip()]
    _only = [s.strip() for s in getattr(a, 'only', '').split(',') if s.strip()]

    # 预检端口与探针 URL 必须同一台服务器，否则「预检连 A、探针连 B」会假绿
    url = os.environ.get('GALLERY_URL') or f'http://127.0.0.1:{a.port}/gallery_v2/index.html'
    base = os.environ.get('GALLERY_BASE') or f'http://127.0.0.1:{a.port}/gallery_v2'
    for nm, v in (('GALLERY_URL', url), ('GALLERY_BASE', base)):
        if f':{a.port}/' not in v:
            raise SystemExit(f'! {nm}={v} 与 --port {a.port} 不是同一台服务器；'
                             f'要么别设 {nm}，要么把它改成 127.0.0.1:{a.port} 上的地址')
    print(f'画廊: {base}  （端口 {a.port}；本项目=8778，8777 多为旧机全库画廊）')

    server_precheck(a.port)
    if a.precheck_only:
        return

    steps = list(STEPS)
    if a.full_ref:
        steps[0] = ('1 l2d_ref_diff 全量', ['l2d_ref_diff.py', '--all'], False)
    t0 = time.time()
    bad, done, env_skip = [], [], []
    for label, args, skippable in steps:
        if any(s in ' '.join(args) for s in skips) and skippable:
            print(f'\n#### {label} —— 按 --skip 跳过', flush=True)
            continue
        # S747 分段跑：--only 只跑匹配的步骤（低内存环境下避免一次跑 19 步）
        # S747 精确匹配：label.startswith(o)（避免 '1' 误匹配 '14'）
        if _only and not any(label.startswith(o) or o in ' '.join(args)
                             for o in _only):
            print(f'\n#### {label} —— 不在 --only 范围，跳过', flush=True)
            continue
        script = os.path.join(HERE, args[0])
        # ═══ 🔴 S746 步骤间清理残留 Chrome（低内存环境的关键）═══
        # ## 根因（S745 实测）
        # ```
        # 服务器**已是多线程**（并发 0.11s = max 而非 sum）⇒ "改 ThreadingHTTPServer"无效
        # 真正瓶颈：**可用内存仅约 2.7 GB**（宿主 DSH 3.5GB + Defender 466MB + 用户程序）
        # 而 19 步**各用不同 Chrome profile** ⇒ 旧实例不被互相清理 ⇒ **内存累积**
        # ⇒ 第 1-2 步 chrome-error / 第 9 步中断
        # ```
        # ## 处置：每步前清掉所有 .diag 残留（profile 不同也一起清）
        _reap_stale_chrome()
        # ═══ 🔴 S769 每步前 re-check 服务器 ═══
        # 审核发现：`_ensure_server` 原先只在 main 开头调 1 次
        # ⇒ 服务器中途死 ⇒ 后续 18 步全 chrome-error ⇒ "神秘中断"
        # ⇒ 必须每步 re-check；仍不可达 ⇒ **归 rc=2（env gap），不当回归**
        _srv_p2, _srv_ok2 = _ensure_server(a.port)
        if not _srv_ok2:
            print(f'\n#### {label} —— 服务器不可达，记 ENV_SKIP(rc=2)',
                  flush=True)
            env_skip.append(f'{label}(服务器不可达，env gap)')
            continue
        print(f'\n#### {label}  {time.strftime("%H:%M:%S")}', flush=True)
        # ═══ 🔴 S766 串跑时禁用 probe_guard 的 purge（清理只留一个权威来源）═══
        # ## 真凶（S766 确认）
        # ```
        # probe_guard.py L176-179 是**无条件**路径：
        #   if time.time() - t0 > timeout: purge_residual()
        # 而 purge 按 `CommandLine -match '\.diag'` 匹配
        # ⇒ **命中所有 .diag Chrome，包括正在跑的那一步**
        # 触发：wf16 第 4 步 → 前序残留累积 > 24 → 等 25s 不降 → 无条件 purge
        #      → 杀掉正在跑的 Chrome ⇒ Stop-Process = TerminateProcess ⇒ **rc=-1**
        # ```
        # ## 修法：wf16 自己已有 `_reap_stale_chrome()`（每步前清）
        # ⇒ 两层清理叠加 = 互杀 ⇒ 串跑时**关掉 probe_guard 那一层**
        env = dict(os.environ, PYTHONIOENCODING='utf-8',
                   GALLERY_URL=url, GALLERY_BASE=base,
                   AL_NO_PURGE='1',
                   INTV_URL=os.environ.get('INTV_URL') or url)
        if args[0] == 'l2d_ref_diff.py':
            # 参考库换源：在线 static.l2d.su 对本项目**整站零覆盖**（根站 403、连试 10 个模型名
            # 全 404，2026-10-27 实测），所以真比对只能走本地参考库。`file://` 已实测可读，
            # 但 `L2D_REF_BASE` 里的空格必须换成 %20（urlopen 不接受裸空格）。
            env.setdefault('L2D_REF_BASE', LOCAL_REF_BASE)
            # 参考库 404 时全部 [SKIP]，这是**上游参考库不可达**，不是 motion 数据失败；
            # 捕获输出明确区分，避免把"没比过"写成通过。
            r = subprocess.run([sys.executable, script] + args[1:], cwd=ROOT, env=env,
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
            print(r.stdout or '', end='')
            if r.stderr:
                print(r.stderr, end='')
            rc = r.returncode
            # 🔴 2026-11-06（§322）**ENV_FAIL_RETRY**：识别「探针环境失败」并自动重试一次
            #    ## 为什么需要
            #    ```
            #    WF-16 连跑前 3 步后 Chrome 资源紧张，第 4 步实测 150.3s 仍未就绪：
            #      `last=('chrome-error://chromewebdata/', 'complete', None)` ⇒ 页面根本没加载
            #    而单跑同一脚本是 **ALL PASS**（两次都是）
            #    ⇒ 这是**环境**不是产品 ⇒ 不能让偶发超时污染回归结论
            #    ```
            #    ## 判据
            #    ```
            #    输出含「页面在预算内未就绪」或「chrome-error://chromewebdata」⇒ 视为环境失败
            #    重试一次；两次都失败才判失败（不掩盖真问题）
            #    ```
            _env_fail = ('页面在预算内未就绪' in (r.stdout or '')) or ('chrome-error://chromewebdata' in (r.stdout or ''))
            if rc and _env_fail:
                print(f'  [ENV_FAIL_RETRY] 探针环境失败（页面未就绪），自动重试一次…', flush=True)
                time.sleep(2.0)
                r2 = subprocess.run([sys.executable, script] + args[1:], cwd=ROOT, env=env,
                                    capture_output=True, text=True, encoding='utf-8', errors='replace')
                print(r2.stdout or '', end='')
                if r2.stderr:
                    print(r2.stderr, end='')
                rc = r2.returncode
                r = r2
                if rc == 0:
                    print(f'  [ENV_FAIL_RETRY] 重试通过 ⇒ 判为通过（首次是环境失败）', flush=True)
            if rc and '没有任何模型真正参与比对' in (r.stdout or ''):
                rc = 0
                env_skip.append(label + '(参考库零覆盖，未参与比对)')
        else:
            r = subprocess.run([sys.executable, script] + args[1:], cwd=ROOT, env=env)
            rc = r.returncode
        print(f'#### {label} 退出码 = {rc}', flush=True)
        # 探针退出码契约（2026-10-27 统一，见 scripts/diag/probe_exit.py）：
        #   0 = 判据成立；1 = 判据不成立（真回归）；2 = 环境缺口（不是回归，也不是通过）；
        #   3 = 未评估（样本不在画廊 / 页面脚本没就绪 / 超时未加载）——**必须记成未通过**，
        #       否则「打印失败但 exit 0」的假绿会一路绿下去。
        if rc == 0:
            done.append(label)
        elif rc == 2:
            env_skip.append(f'{label}(exit 2，环境缺口)')
        elif rc == 3:
            bad.append(f'{label}(exit 3，未评估)')
        else:
            bad.append(f'{label}(exit {rc})')

    print(f'\n===== 汇总（{time.time()-t0:.0f}s）=====')
    print('通过:', ', '.join(done) or '无')
    if env_skip:
        print('环境跳过:', ', '.join(env_skip))
    if bad:
        print('未通过:', ', '.join(bad))
        sys.exit(1)
    print('六件套全部通过（环境跳过项不计入通过，见上）')


if __name__ == '__main__':
    main()
