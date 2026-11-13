"""枚举真源里「秘书舰 live2d」的全部互动机制，并对比我们页面已实现的部分。

## 为什么需要这个脚本
用户反复反馈「某些判定区点了没反应」。根因排查发现：
我一直只读 `view/ship/live2d.lua`（船坞细节页），
而**秘书舰位置用的是 `view/newmain/view/painting/mainlive2dpainting.lua`
→ `view/ship/live2dpainting.lua`（Live2DPainting 类，独立实现）**。

两个类的 `onPointDown/Up/Drag` 与 `EventAction` 都各自一份，
行为可能有差异 —— 只对照 live2d.lua 实现就一定漏。

## 本脚本做什么（只读，不改）
① 从 live2dpainting.lua 抽出全部「行为相关」函数名与关键字段访问
② 从 live2d.lua 抽同样的清单
③ 差集：live2dpainting 有而 live2d 没有的 ⇒ 我们可能漏实现的机制
④ 对每个机制名，在 gallery_src/index.html 里 grep，标记「已提及 / 未提及」
"""
import io
import json
import os
import re

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship'
NEWMAIN = r'D:\AzurlaneLuaScripts\CN\view\newmain\view\painting'

PAINT = os.path.join(LUA, 'live2dpainting.lua')
SHIP = os.path.join(LUA, 'live2d.lua')
MNL2D = r'D:\AzurLaneLuaScripts\CN\view\newmain\view\painting\mainlive2dpainting.lua'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')

# 关注的行为关键字（真源里决定「点了有没有反应」的那些）
KEYS = [
    'onPointDown', 'onPointUp', 'onPointDrag', 'GetDragPart', 'GetTouchPart',
    'EventAction', 'FinishAction', 'startDrag', 'stopDrag', 'updateTrigger',
    'updateParameterValue', 'updateRelationValue', 'updateStateData', 'updateStepData',
    'isActionTriggerAble', 'setTriggerActionFlag', 'checkClickAction', 'checkReset',
    'setParameterRevert', 'changeParameComAble', 'fillterAction', 'onEventCallback',
    'onEventNotice', 'onListenerEvent', 'onListenerTrigger', 'updateCircleDrag',
    'isApplyStopDrag', 'AddParameterValue', 'setTargetValue', 'saveData', 'loadData',
    'clearData', 'actionListIndex', 'triggerActionTime', 'nextTriggerTime',
    'delayTargetTime', 'prepareTargetValue', 'parameterTargetValue', '_active',
    'firstStop', 'firstActive', 'l2dIsPlaying', 'isTriggerAtion',
]


def load(p):
    if not os.path.exists(p):
        return None
    return io.open(p, encoding='utf-8', errors='replace').read()


def scan(src, keys):
    """返回 {key: 出现次数}（只看有出现的）。"""
    if src is None:
        return {}
    return {k: len(re.findall(re.escape(k), src)) for k in keys if re.search(re.escape(k), src)}


def main():
    paint = load(PAINT)
    ship = load(SHIP)
    mn = load(MNL2D)
    html = load(HTML)

    print('=== 文件存在性 ===')
    for name, p, s in (('live2dpainting.lua(秘书舰? 实际是立绘模式)', PAINT, paint),
                       ('live2d.lua(船坞)', SHIP, ship),
                       ('mainlive2dpainting.lua(新主页秘书舰)', MNL2D, mn),
                       ('gallery_src/index.html', HTML, html)):
        print('  %-42s %s (%d 字节)'
              % (name, 'OK' if s else '缺失', len(s) if s else 0))

    cp = scan(paint, KEYS)
    cs = scan(ship, KEYS)

    print()
    print('=== 关键机制在三个真源文件里的出现次数 ===')
    print('%-28s %10s %10s %10s %10s' % ('机制', 'painting', 'live2d', 'mainL2D', 'html提及'))
    cm = scan(mn, KEYS)
    only_paint = []
    for k in KEYS:
        a, b, c = cp.get(k, 0), cs.get(k, 0), cm.get(k, 0)
        h = len(re.findall(re.escape(k), html or '')) if html else 0
        mark = ''
        if a and not b:
            mark = '  ★ painting 独有'
            only_paint.append(k)
        print('%-28s %10d %10d %10d %10d%s' % (k, a, b, c, h, mark))

    print()
    print('=== painting 有而 live2d.lua 没有的机制（可能漏实现）===')
    for k in only_paint:
        h = len(re.findall(re.escape(k), html or '')) if html else 0
        print('  %-28s html 提及 %d 次 %s' % (k, h, '← 疑似未实现' if h == 0 else ''))

    # 反向：live2d 有而 painting 没有
    only_ship = [k for k in KEYS if cs.get(k, 0) and not cp.get(k, 0)]
    print()
    print('=== live2d.lua 有而 painting 没有（说明两者不同构）===')
    for k in only_ship:
        print('  %-28s' % k)

    out = os.path.join(ROOT, '.diag', 'mechanism_diff.json')
    json.dump({'painting': cp, 'live2d': cs, 'mainlive2d': cm,
               'only_painting': only_paint, 'only_live2d': only_ship},
              io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print()
    print('→ %s' % out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
