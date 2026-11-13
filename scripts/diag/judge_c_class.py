"""判定 C 类 15 个机制：词条链 / 语音链 / 部位状态。

## 为什么单独一批
它们全部来自 `shipwordhelper.lua` + `mainbasepainting.lua`，
是「取词 + 取语音 + 词条上限」这一条链的不同环节。
页面用自己的一套（`SW` / `skin_words.json` / `character_voice`）实现了大部分，
但**是否等价**必须逐个比对真源语义，不能凭名字猜。

## 判据方法
对每个机制读真源实现 → 找页面等价物 → 比较**关键语义**（不是名字）。
"""
import io
import json
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')


def read_lua(rel):
    p = os.path.join(LUA, rel.replace('/', os.sep))
    if not os.path.exists(p):
        return None
    return io.open(p, encoding='utf-8', errors='replace').read()


def show_func(src, name, ctx=22):
    """打印真源某函数实现。"""
    lines = src.split('\n')
    for i, l in enumerate(lines):
        if re.search(r'slot\d*\.' + re.escape(name) + r'\s*=\s*function', l):
            print('  [真源] %s（L%d）' % (name, i + 1))
            for k in range(i, min(len(lines), i + ctx)):
                t = lines[k].rstrip()
                if not t:
                    continue
                print('    %s' % t[:112])
                if k > i and re.match(r'^\s*end\s*$', t):
                    break
            return True
    print('  [真源] %s 未找到' % name)
    return False


def html_grep(pattern, label, limit=6):
    s = io.open(HTML, encoding='utf-8', errors='replace').read()
    lines = s.split('\n')
    hits = []
    for i, l in enumerate(lines, 1):
        if re.search(pattern, l):
            hits.append((i, l.strip()[:100]))
    print('  [页面] %s → %d 处' % (label, len(hits)))
    for ln, t in hits[:limit]:
        print('    L%-6d %s' % (ln, t))
    return len(hits)


TARGETS = [
    ('ExistVoiceKey', 'view/helper/shipwordhelper.lua',
     r"voice_key|CV_KEY_BAN|__l2VoiceKey", '语音键是否可用（禁音判定）'),
    ('ExistDifferentWord', 'view/helper/shipwordhelper.lua',
     r"skin_words_extra|_extra|wordsExtra", '词条是否有 extra 变体'),
    ('GetL2dCvCalibrate', 'view/helper/shipwordhelper.lua',
     r"l2d_voice_calibrate|calibrate", '语音校准（字幕对齐）'),
    ('GetL2dSoundEffect', 'view/helper/shipwordhelper.lua',
     r"l2d_se|soundEffect|sound_effect", '语音音效'),
    ('GetWordAndCV', 'view/helper/shipwordhelper.lua',
     r"getParameterValueByIndex|GetWordAndCV|wordAndCv", '词条+语音联合取'),
    ('RawGetWord', 'view/helper/shipwordhelper.lua',
     r"rawWord|RawGetWord|skin_words", '原始取词'),
    ('RawGetCVKey', 'view/helper/shipwordhelper.lua',
     r"rawCvKey|RawGetCVKey|cv_key", '原始语音键'),
    ('GetShipWord', 'view/helper/shipwordhelper.lua',
     r"GetShipWord|SW\[|SW\.", '取词入口'),
    ('GetSpecialTouchEvent', 'view/newmain/view/painting/mainbasepainting.lua',
     r"paintingTouchEvents|SpecialTouch|getPaintingTouchEvents", '特殊触摸事件'),
    ('GetPartStateType', 'view/newmain/view/painting/mainbasepainting.lua',
     r"PartStateType|partStateType|parts_data", '部位状态类型'),
    ('updatePartCotent', 'view/newmain/view/painting/mainbasepainting.lua',
     r"updatePartsParameter|partContent|partCotent", '部位内容更新'),
    ('GetCvDataForShip', 'view/helper/shipwordhelper.lua',
     r"GetCvDataForShip|cvData|voiceData", '取 cv 数据'),
    ('ExistExCv', 'view/helper/shipwordhelper.lua',
     r"ex_cv|ExCv|extra_cv", '额外语音'),
    ('ExistDifferentExWord', 'view/helper/shipwordhelper.lua',
     r"extra|_ex\b", 'extra 词条'),
    ('ExistDifferentMainExWord', 'view/helper/shipwordhelper.lua',
     r"main_extra|mainExtra", 'main 的 extra 词条'),
]


def main():
    print('=' * 82)
    print('C 类判定：真源实现 vs 页面等价物')
    print('=' * 82)
    for name, rel, page_pat, desc in TARGETS:
        print()
        print('── %s（%s）──' % (name, desc))
        src = read_lua(rel)
        if src:
            show_func(src, name)
        n = html_grep(page_pat, page_pat[:40])
        print('  ⇒ 页面命中 %d 处 %s' % (n, '（有等价物，需语义核对）' if n else '（★ 无等价物）'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
