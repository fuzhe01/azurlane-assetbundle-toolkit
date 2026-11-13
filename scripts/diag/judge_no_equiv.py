"""判定「页面无等价物」的 7 项机制：不实现会有什么**可观测后果**？

## 判据方法（不猜，看调用链）
对每个机制：
① 在真源里找它的**调用点**（谁用它、用它决定什么）
② 判断该决定是否影响用户可见行为
③ 若影响 ⇒ 真缺陷；若只影响游戏内 UI/流程 ⇒ 不适用

## 七项
```
ExistVoiceKey        语音键 != CV_KEY_BAN（禁音皮肤不出声）
GetL2dCvCalibrate    语音校准（字幕/语音对齐偏移）
GetL2dSoundEffect    语音音效（某些词的附加 SE）
RawGetCVKey          原始 cv key（取语音文件路径）
GetCvDataForShip     取 cv 数据（词+语音联合）
ExistExCv            额外语音是否存在
GetSpecialTouchEvent 立绘模式特殊触摸事件
```
"""
import io
import os
import re
import sys

LUA = r'D:\AzurLaneLuaScripts\CN'

TARGETS = ['ExistVoiceKey', 'GetL2dCvCalibrate', 'GetL2dSoundEffect',
           'RawGetCVKey', 'GetCvDataForShip', 'ExistExCv', 'GetSpecialTouchEvent']

# 搜索范围：全部 lua（找调用点）
SEARCH_DIRS = ['view', 'gamecfg', 'model']


def iter_lua():
    for d in SEARCH_DIRS:
        base = os.path.join(LUA, d)
        if not os.path.exists(base):
            continue
        for dirpath, _, names in os.walk(base):
            for n in names:
                if n.endswith('.lua'):
                    yield os.path.join(dirpath, n)


def main():
    print('扫描调用点（view / gamecfg / model 全量）...')
    files = list(iter_lua())
    print('  lua 文件 %d 个' % len(files))

    contents = []
    for p in files:
        try:
            s = io.open(p, encoding='utf-8', errors='replace').read()
        except Exception:
            continue
        contents.append((p, s))

    for t in TARGETS:
        print()
        print('=' * 80)
        print('### %s' % t)
        defs, calls = [], []
        for p, s in contents:
            rel = p.replace(LUA + os.sep, '')
            if re.search(r'slot\d*\.' + re.escape(t) + r'\s*=\s*function', s):
                defs.append(rel)
            # 调用：xxx:t( 或 xxx.t( 或裸 t(
            for m in re.finditer(r'[:.]' + re.escape(t) + r'\s*\(', s):
                # 排除定义行本身
                line_no = s[:m.start()].count('\n') + 1
                line = s.split('\n')[line_no - 1].strip()
                if '= function' in line:
                    continue
                calls.append((rel, line_no, line[:96]))
        print('  定义于: %s' % (defs or '（未找到）'))
        print('  调用点 %d 个:' % len(calls))
        seen = set()
        for rel, ln, line in calls[:14]:
            key = (rel, ln)
            if key in seen:
                continue
            seen.add(key)
            print('    %-46s L%-5d %s' % (rel[:46], ln, line[:88]))
        if not calls:
            print('    （无调用点 ⇒ 死代码 / 或由 C# 侧调）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
