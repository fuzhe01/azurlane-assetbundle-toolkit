"""总体归因的量化取证：把「为什么会反复出问题」变成可数的东西。

## 要量的五个量
① 单文件规模：index.html 行数 / 注释行占比 / 代码行密度
② 解耦出口数量：`window.__l2*` 有多少个（越多说明层间越靠全局变量通信）
③ onUp 的提前 return 数量（每个都是一条"静默丢弃"路径）
④ 真源文件分布：秘书舰 live2d 机制横跨几个文件 / 几个目录
⑤ 判据脚本数量 vs 真源文件数量
"""
import io
import os
import re

ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')
LUA_ROOT = r'D:\AzurLaneLuaScripts\CN'


def stat_html():
    src = io.open(HTML, encoding='utf-8', errors='replace').read()
    lines = src.split('\n')
    n = len(lines)
    # 注释行：以 // /* * 开头（去缩进后）
    cmt = 0
    for l in lines:
        s = l.strip()
        if s.startswith('//') or s.startswith('/*') or s.startswith('*') or s.startswith('<!--'):
            cmt += 1
    # 出口数量
    exits = set(re.findall(r'window\.(__l2\w+|__L2\w+)', src))
    # 早退
    returns = len(re.findall(r'\breturn;', src))
    # 注释里的经验教训条数（§ 引用）
    sec = len(set(re.findall(r'§(\d+[a-z]?)', src)))
    print('=== ① index.html 规模 ===')
    print('  总行数        : %d' % n)
    print('  纯注释行      : %d (%.1f%%)' % (cmt, 100.0 * cmt / n))
    print('  裸 return;    : %d' % returns)
    print('  引用的 §条目  : %d 个不同编号（历史踩坑记录）' % sec)
    print('  解耦出口数    : %d 个 window.__l2* / __L2*' % len(exits))
    return exits


def stat_lua():
    print()
    print('=== ④ 真源分布：秘书舰 live2d 机制横跨多少文件 ===')
    groups = {
        '船坞 L2D（live2d.lua 系）': ['view/ship/live2d.lua',
                                 'view/ship/live2ddrag.lua',
                                 'view/ship/live2dextend.lua'],
        '立绘模式（live2dpainting.lua 系）': ['view/ship/live2dpainting.lua'],
        '秘书舰入口（newmain/painting 系）': [
            'view/newmain/view/painting/mainlive2dpainting.lua',
            'view/newmain/view/painting/mainbasepainting.lua',
            'view/newmain/view/painting/maincvloader.lua',
            'view/newmain/view/painting/mainwordview.lua',
            'view/newmain/view/painting/mainasmrchatview.lua'],
        '事件/词条表（gamecfg 系）': ['gamecfg/assistantinfo.lua',
                                'view/helper/shipwordhelper.lua'],
    }
    total = 0
    for g, files in groups.items():
        tot = 0
        for f in files:
            p = os.path.join(LUA_ROOT, f.replace('/', os.sep))
            if os.path.exists(p):
                tot += os.path.getsize(p)
        total += tot
        print('  %-34s %2d 文件  %8.1f KB' % (g, len(files), tot / 1024.0))
    print('  %-34s %8.1f KB' % ('合计', total / 1024.0))

    # C# 侧无法反编译的接口（Lua 里只有调用，没有实现）
    print()
    print('=== ⑤ 「Lua 只看得见调用、看不见实现」的 C# 接口 ===')
    probes = ['GetTouchPart', 'GetDragPart', 'GetTouchEvent', 'Live2dChar',
              'SetTouchParts', 'GetLength', 'PlaySoundEffect_V3']
    for name in probes:
        hits = 0
        for f in ('view/ship/live2d.lua', 'view/ship/live2dpainting.lua',
                  'view/ship/live2ddrag.lua'):
            p = os.path.join(LUA_ROOT, f.replace('/', os.sep))
            if os.path.exists(p):
                s = io.open(p, encoding='utf-8', errors='replace').read()
                hits += len(re.findall(re.escape(name), s))
        print('  %-22s Lua 里出现 %3d 次，**实现不可见**（C# 侧）' % (name, hits))


def stat_judges():
    print()
    print('=== ⑥ 判据脚本 vs 真源 ===')
    d = os.path.join(ROOT, 'scripts', 'diag')
    py = [f for f in os.listdir(d) if f.endswith('.py')]
    verify = [f for f in py if f.startswith('verify_')]
    probe = [f for f in py if f.startswith('probe_')]
    print('  scripts/diag 下  .py 总 %d ｜ verify_* %d ｜ probe_* %d'
          % (len(py), len(verify), len(probe)))
    # 其中涉及 live2d 的
    l2 = [f for f in py if 'l2' in f.lower() or 'live2d' in f.lower()]
    print('  含 l2/live2d 的 : %d' % len(l2))


if __name__ == '__main__':
    stat_html()
    stat_lua()
    stat_judges()
