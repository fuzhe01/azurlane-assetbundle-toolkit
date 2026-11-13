"""系统盘点：Live2D 交互机制的完整清单（真源侧）。

## 目的（治根因一：靠文件名猜相关性）
不从"我记得有什么"出发，而是**从真源文件里机器抽取**所有机制名，
再与页面实现对照，得出「已实现 / 部分实现 / 未实现 / 真源无驱动」四态。

## 抽取源（四层，全量）
```
ship/live2d.lua           船坞入口
ship/live2ddrag.lua       拖拽核心（机制最密）
ship/live2dextend.lua     平滑算法
ship/live2dpainting.lua   立绘模式
newmain/view/painting/*   秘书舰入口（mainlive2dpainting/mainbasepainting/maincvloader/mainwordview/mainasmrchatview）
gamecfg/assistantinfo.lua 事件/词条
view/helper/shipwordhelper.lua 词条上限
```

## 输出
`.diag/l2d_mechanism_inventory.json` + 控制台表格
"""
import io
import json
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')

SOURCES = [
    ('view/ship/live2d.lua', '船坞入口'),
    ('view/ship/live2ddrag.lua', '拖拽核心'),
    ('view/ship/live2dextend.lua', '平滑算法'),
    ('view/ship/live2dpainting.lua', '立绘模式'),
    ('view/newmain/view/painting/mainlive2dpainting.lua', '秘书舰入口'),
    ('view/newmain/view/painting/mainbasepainting.lua', '秘书舰基类'),
    ('view/newmain/view/painting/maincvloader.lua', '语音加载'),
    ('view/newmain/view/painting/mainwordview.lua', '台词视图'),
    ('view/newmain/view/painting/mainasmrchatview.lua', 'ASMR 视图'),
    ('gamecfg/assistantinfo.lua', '事件表'),
    ('view/helper/shipwordhelper.lua', '词条上限'),
]

# 机制名前缀白名单（避免把引擎 API 当业务机制）
BIZ_PREFIX = ('DRAG_', 'ON_', 'EVENT_', 'STATE_', 'WORD_TYPE_')
BIZ_KEYWORDS = ('Touch', 'Drag', 'Trigger', 'Event', 'Listener', 'Relation',
                'Parts', 'Circle', 'React', 'Word', 'Voice', 'Chat', 'ASMR',
                'Assistant', 'Intimacy', 'Motion', 'Action', 'Parameter')


def load(rel):
    p = os.path.join(LUA, rel.replace('/', os.sep))
    if not os.path.exists(p):
        return None
    return io.open(p, encoding='utf-8', errors='replace').read()


def extract_defs(src):
    """抽 slot0.Xxx = function / slot0.Xxx = 常量"""
    funcs = set()
    consts = set()
    for line in src.split('\n'):
        m = re.match(r'^\s*slot\d*\.([A-Za-z_]\w*)\s*=\s*function', line)
        if m:
            funcs.add(m.group(1))
            continue
        m = re.match(r'^\s*slot\d*\.([A-Z_][A-Z0-9_]*)\s*=\s*(.+)$', line)
        if m:
            consts.add((m.group(1), m.group(2).strip()[:40]))
    return funcs, consts


def main():
    print('=== 真源机制清单（机器抽取）===')
    allfunc = {}
    allconst = {}
    for rel, label in SOURCES:
        src = load(rel)
        if src is None:
            print('  %-46s ❌ 缺失' % rel)
            continue
        f, c = extract_defs(src)
        for x in f:
            allfunc.setdefault(x, []).append(rel)
        for k, v in c:
            allconst.setdefault(k, []).append((rel, v))
        print('  %-46s %-10s %3d 函数 / %2d 常量'
              % (rel, label, len(f), len(c)))

    # 筛出业务机制（排除明显的工具函数）
    EXCLUDE = {'Ctor', 'ctor', 'New', 'GenerateData', 'Dispose', 'Update',
               'Start', 'Awake', 'OnDestroy', 'OnLoad', 'OnUnload', 'OnEnable',
               'OnDisable', 'OnEnter', 'OnExit', 'Initialize', 'Init',
               'SetActive', 'GetInstance', 'ToString', 'IsNil'}
    biz = {k: v for k, v in allfunc.items() if k not in EXCLUDE}

    html = io.open(HTML, encoding='utf-8', errors='replace').read()

    print()
    print('=== 四态判定：真源有 ⇒ 页面有没有 ===')
    print('%-30s %-8s %-6s %s' % ('机制', '真源文件数', 'html', '判定'))
    rows = []
    for name in sorted(biz):
        files = biz[name]
        n = len(re.findall(r'\b' + re.escape(name) + r'\b', html))
        if n >= 2:
            verdict = '已实现(多处引用)'
        elif n == 1:
            verdict = '仅提及1次(可疑)'
        else:
            verdict = '★ 未实现/未提及'
        rows.append({'name': name, 'files': files, 'html_hits': n,
                     'verdict': verdict})
        print('%-30s %-8d %-6d %s' % (name, len(files), n, verdict))

    # 常量（状态机/事件码）单独列
    print()
    print('=== 真源常量（状态机 / 事件码）===')
    bizconst = {k: v for k, v in allconst.items()
                if any(k.startswith(p) for p in BIZ_PREFIX)
                or any(w in k for w in BIZ_KEYWORDS)}
    for k in sorted(bizconst):
        n = len(re.findall(re.escape(k), html))
        if n == 0:
            print('  %-32s %-26s ★ html 未提及' % (k, bizconst[k][0][1][:26]))
        else:
            print('  %-32s %-26s html %d 次' % (k, bizconst[k][0][1][:26], n))

    out = os.path.join(ROOT, '.diag', 'l2d_mechanism_inventory.json')
    json.dump({'functions': rows,
               'consts': {k: [{'file': a, 'val': b} for a, b in v]
                          for k, v in bizconst.items()}},
              io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print()
    miss = [r['name'] for r in rows if r['html_hits'] == 0]
    print('★ html 完全未提及的机制函数: %d 个' % len(miss))
    for m in miss:
        print('    %-30s (定义于 %s)' % (m, biz[m][0]))
    print()
    print('→ %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
