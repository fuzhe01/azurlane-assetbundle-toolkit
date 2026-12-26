# -*- coding: utf-8 -*-
"""全项目唯一的路径出口：仓库根 + 外部工具位置，**换电脑/换用户名不用改代码**。

以前 21 个脚本把 `D:\\Azur Lane Assets` 和 `C:\\Users\\KLLM\\...` 写死在源码里，
其中 13 阶段调用链上 9 个 —— 换盘符或换用户名不是"迁移困难"，是**必炸**：
`mumu_sync` 会把包拉到错误的目录、diff 会拿错根（然后报"全部新增"，白下一遍 28.9GB）。

优先级（从高到低）：
  1. 环境变量 `AL_ASSETS_ROOT` —— 明确指定仓库根；
  2. 由本文件位置推导（`scripts/paths.py` 的上一级就是根）—— 双击 .bat、任何 cwd 都对；
  3. 都没有 ⇒ 抛错，**不猜、不用旧默认值**（猜错的代价是把资产写进别人的目录）。

外部工具同理：`AL_VGMSTREAM` / `AL_FFMPEG` / `AL_CHROME` 优先，其次 PATH，其次已知安装位置。
判据：`py -3 scripts/diag/check_paths.py`（不许再有脚本里出现写死的盘符）。
"""
import os
import glob
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _root_from_env():
    v = (os.environ.get('AL_ASSETS_ROOT') or '').strip().strip('"')
    if not v:
        return None
    p = os.path.abspath(os.path.expanduser(v))
    if not os.path.isdir(p):
        raise RuntimeError(f'AL_ASSETS_ROOT 指向的目录不存在：{p}')
    return p


ROOT = _root_from_env() or os.path.dirname(HERE)
if not os.path.isdir(os.path.join(ROOT, 'scripts')):
    raise RuntimeError(f'推导出的仓库根不像本项目（下面没有 scripts/）：{ROOT}\n'
                       f'    正常应当是含 scripts/、files/、Output/ 的那个目录；'
                       f'要手工指定就设环境变量 AL_ASSETS_ROOT')

FILES = os.path.join(ROOT, 'files')
AB = os.path.join(FILES, 'AssetBundles')          # 源包根
OUT = os.path.join(ROOT, 'Output')                # 正式产物根
DOCS = os.path.join(ROOT, 'docs')
WORK = os.path.join(ROOT, '.diag', 'pipeline')    # 编排器唯一的落盘区

# 游戏 Lua 脚本（真源之一，不在仓库内）。AL_LUA_ROOT 可覆盖。
# 缺席不是错误：只有读 Lua 的脚本需要它，其余脚本不应因此炸。
LUA = os.environ.get('AL_LUA_ROOT') or r'D:\AzurLaneLuaScripts\CN'

# 派生产物里被到处引用的那几个
DEP_BUNDLE = os.path.join(AB, 'dependencies')
MANIFEST_PATH = os.path.join(OUT, 'dependency_manifest.json')
SHIP_META = os.path.join(OUT, 'ship_meta.json')
PAINT_OUT = os.path.join(OUT, 'Paintings_v2')
SPINE_OUT = os.path.join(OUT, 'Spine_v2')
LIVE2D_OUT = os.path.join(OUT, 'Live2D')
CG_OUT = os.path.join(OUT, 'CG_v2')
AUDIO_OUT = os.path.join(OUT, 'Audio')
GALLERY_OUT = os.path.join(OUT, 'gallery_v2')
ERRORS_LOG = os.path.join(DOCS, 'ERRORS.log')
LIVE2D_SRC = os.path.join(AB, 'live2d')      # 源包侧（产物侧是 LIVE2D_OUT）


def tool(env_var, which_name, *candidates):
    """外部可执行文件：env 优先 → PATH → 已知安装位置。都找不到返回 ''（调用方自己判红）。"""
    v = (os.environ.get(env_var) or '').strip().strip('"')
    if v:
        return v if os.path.isfile(v) else ''
    names = (which_name,) if isinstance(which_name, str) else tuple(which_name)
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return ''


_USER = os.path.expanduser('~')
VGMSTREAM = tool('AL_VGMSTREAM', 'vgmstream-cli',
                 os.path.join(_USER, 'AppData', 'Local', 'vgmstream', 'vgmstream-cli.exe'))
FFMPEG = tool('AL_FFMPEG', 'ffmpeg',
              os.path.join(_USER, 'AppData', 'Local', 'ffmpeg', 'ffmpeg.exe'),
              os.path.join(_USER, 'AppData', 'Local', 'ffmpeg', 'bin', 'ffmpeg.exe'),
              os.path.join(_USER, 'AppData', 'Local', 'Microsoft', 'WinGet', 'Links', 'ffmpeg.exe'))

def _mumu_adb_candidates():
    """MuMu install roots from Windows environment, including versioned layouts."""
    roots = []
    for key in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
        value = os.environ.get(key)
        if value and value not in roots:
            roots.append(value)
    candidates = []
    for root in roots:
        candidates.extend(glob.glob(os.path.join(
            root, 'Netease', 'MuMu', 'nx_device', '*', 'shell', 'adb.exe')))
        candidates.extend([
            os.path.join(root, 'Netease', 'MuMu', 'nx_main', 'adb.exe'),
            os.path.join(root, 'Netease', 'MuMuPlayer', 'nx_main', 'adb.exe'),
        ])
    return sorted(set(candidates), reverse=True)


MUMU_ADB_CANDIDATES = _mumu_adb_candidates()
MUMU_ADB = tool('AL_ADB', 'adb', *MUMU_ADB_CANDIDATES) or next(
    (p for p in MUMU_ADB_CANDIDATES if os.path.isfile(p)), '')
MUMU_MANAGER = (os.path.join(os.path.dirname(MUMU_ADB), 'MuMuManager.exe')
                if MUMU_ADB else '')
# Chrome 家族：Chrome 优先，Edge 兜底（两者都是 Chromium，同样支持 `--headless=new` + CDP，
# 这样"只有 Edge 的机器"也能跑 diag 探针，而不是 30 个脚本集体 filenotfound）。
CHROME = tool('AL_CHROME', ('chrome', 'google-chrome', 'chromium', 'chromium-browser'),
              r'C:\Program Files\Google\Chrome\Application\chrome.exe',
              r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
              os.path.join(_USER, 'AppData', 'Local', 'Google', 'Chrome', 'Application', 'chrome.exe'),
              r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
              r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
              '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
              '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
              '/usr/bin/google-chrome',
              '/usr/bin/chromium',
              '/usr/bin/chromium-browser')


def chrome_or_die():
    """`diag/` 探针专用：找不到浏览器就**当场给出可执行的补救句**再退出。

    不要把 `CHROME = P.CHROME` 直接喂给 `subprocess.Popen`——空了只会得到
    `FileNotFoundError: [WinError 2]`，读的人根本不知道缺的是环境变量。
    """
    if not CHROME:
        raise SystemExit('找不到 Chrome/Edge：设环境变量 AL_CHROME 指向浏览器 exe 再跑，'
                         '或把 chrome.exe 放进 PATH')
    return CHROME.replace(os.sep, '/')


def rel(p):
    """给日志/界面看的短路径（不在根下面时原样返回，别抛）。"""
    try:
        return os.path.relpath(p, ROOT)
    except ValueError:              # 跨盘符时 relpath 会抛，这里只影响显示
        return p


# ===== 旧存档（legacy archive）出口 =====
# 2026-11-04（§206 仓库分叉事故）：本仓库曾与 `Azur Lane Assets` 是两个独立克隆，
# 于是 40+ 个脚本把那个副本的绝对路径写死在源码里。后果极隐蔽：
# `serve_live2d.py` 服务的其实是**旧副本的产物**，导致"改了但页面没变化"查了一整天。
#
# 现约定：**任何"另一个仓库/存档"的路径，一律经本函数取**，不要再写死盘符。
#   · `AL_ARCHIVE_ROOT` 环境变量优先（换机器时只改一个环境变量）；
#   · 其次按已知候选探测（存在才算命中）；
#   · **都没有就返回 None** —— 不猜。调用方据此决定"降级"还是"硬失败"，
#     绝不允许静默地用某个猜出来的路径继续跑（那正是本事故的形态）。
_ARCHIVE_CANDIDATES = (
    r'D:\Azur Lane Assets',
    os.path.join(_USER, 'Azur Lane Assets'),
)


def archive_root():
    """旧存档根；不存在返回 None（**不猜、不建目录**）。"""
    v = (os.environ.get('AL_ARCHIVE_ROOT') or '').strip().strip('"')
    if v:
        p = os.path.abspath(os.path.expanduser(v))
        if os.path.isdir(p):
            return p
        raise RuntimeError(f'AL_ARCHIVE_ROOT 指向的目录不存在：{p}')
    for c in _ARCHIVE_CANDIDATES:
        if os.path.isdir(c):
            return c
    return None


ARCHIVE = archive_root()                 # 可能为 None，调用方必须判空
ARCHIVE_OUT = os.path.join(ARCHIVE, 'Output') if ARCHIVE else None


# 🔴 2026-11-07（§368）**调用外部 CLI 必须带 `creationflags=NO_WINDOW`**
#    ## 事故（用户直接投诉）
#    ```
#    脚本用 `subprocess.run()` 调 vgmstream / ffmpeg 时没传 creationflags
#    ⇒ Windows 给每个子进程**分配一个新的控制台窗口**，用完就关
#    ⇒ 全量音频导出（2795 包 × 每包 1 次 vgmstream + 每 cue 1 次 ffmpeg）
#      ⇒ **几万个窗口闪烁** ⇒ 用户无法忍受，重启了 DSH
#    ```
#    ## 判据
#    ```
#    凡是 `subprocess.run/Popen/call/check_output` 调**控制台程序**，一律传
#      creationflags=NO_WINDOW
#    ⇒ 否则用户看到的不是"后台任务"，是**满屏闪窗**
#    ⇒ 这条对长跑批处理尤其致命：它会把用户逼到主动打断，任务永远跑不完
#    ```
#    ⚠️ 自查：`py -3 scripts/diag/check_subprocess_no_window.py`
NO_WINDOW = 0x08000000 if os.name == 'nt' else 0     # CREATE_NO_WINDOW


def report():
    return {'root': ROOT, 'ab_exists': os.path.isdir(AB), 'out_exists': os.path.isdir(OUT),
            'vgmstream': VGMSTREAM, 'ffmpeg': FFMPEG, 'chrome': CHROME,
            'from_env': bool(os.environ.get('AL_ASSETS_ROOT')),
            'archive': ARCHIVE, 'archive_out': ARCHIVE_OUT,
            'archive_from_env': bool(os.environ.get('AL_ARCHIVE_ROOT'))}


if __name__ == '__main__':
    import json
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    print(json.dumps(report(), ensure_ascii=False, indent=1))
