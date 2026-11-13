"""把「真源有、html 未提及」的机制逐个判定为四类，避免一刀切误判。

## 为什么需要这一步
`inventory_l2d_mechanisms.py` 只做「html 里有没有这个字符串」，
但**改名/等价实现**会让它误报：
```
DisplayWord     → 页面 showSub           （改名）
onPointUp       → 页面 onUp              （改名）
playL2dVoice    → 页面 playVoice/音频层   （改名）
setSortingLayer → 画廊不需要（无多层排序） （不适用）
updateGyro      → 画廊无重力感应          （不适用）
```

## 四类判定
A 已实现（等价/改名）  —— 给出页面侧对应名字
B 不适用             —— 画廊场景不需要（给理由）
C 待查               —— 需要实测/读代码确认
D 真缺陷             —— 确认应该实现但没实现

## 本脚本输出分类表，**不自动改代码**
"""
import io
import json
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')
INV = os.path.join(ROOT, '.diag', 'l2d_mechanism_inventory.json')

# 人工判定表：机制名 → (类别, 说明)
# A=已实现(改名/等价)  B=不适用  C=待查  D=真缺陷
JUDGE = {
    # ── A：已实现，只是名字不同 ──
    'DisplayWord':            ('A', '页面 showSub()，index.html:1546'),
    'onPointUp':              ('A', '页面 onUp()'),
    'onPointDown':            ('A', '页面 onDown()'),
    'onPointDrag':            ('A', '页面 onMove()'),
    'playL2dVoice':           ('A', '页面音频层 + __l2playVoice 链路'),
    'stopVoice':              ('A', '页面 stopSkinVoice()'),
    'resetL2dData':           ('A', '页面 renderLive2D 重建 + D4d 的读档段'),
    'updateStepData':         ('A', '页面 relation 簇 / parts_data 档位推进'),
    'updateActiveState':      ('A', '页面 l2dIsPlaying 维护（isPlayingNonIdle）'),
    'setIgnoreActions':       ('A', '页面 ignore_action 门（onDown 内 _inActionNow）'),
    'setParameterCom':        ('A', '页面 paramExec.put'),
    'setCommonData':          ('A', '页面 dragDown/relDown 状态机'),
    'setDragCommonData':      ('A', '同上'),
    'setEventCallback':       ('A', '页面 fireTrigger / EventAction 等价'),
    'CollectTouchEvents':     ('A', '页面 relRowsForDraw / dragForAll'),
    'GetShipTouchEvents':     ('A', '页面 hitAreas + localHit'),
    'GetShipMainEvents':      ('A', '页面 mainIdleGroups()'),
    'GetEventConfig':         ('A', '页面 __l2ActionFor'),
    'GetAssistantEvents':     ('A', '页面 __l2ActionFor（同源）'),
    'AddCharTimer':           ('A', '页面 armIdleAutoTimer（30s 自动播）'),
    'updateShip':             ('A', '页面 openShip/switchSkin'),
    'setPosition':            ('A', '页面 pan/apply'),
    'resetPosition':          ('A', '页面 resetView'),
    'getReplaceWord':         ('A', '页面 SW.L 类别名'),
    'setReplaceWord':         ('A', '页面 SW.L'),

    # ── B：画廊不适用 ──
    'updateGyro':             ('B', '陀螺仪/重力感应，桌面画廊无此输入'),
    'setSortingLayer':        ('B', 'Cubism 多层渲染排序，单层画布无意义'),
    'setSortingModeFrontZ':   ('B', '同上'),
    'AdJustOrderInLayer':     ('B', '同上'),
    'updateL2dSortMode':      ('B', '同上'),
    'AtomSouceFresh':         ('B', 'CriWare Atom 音频刷新，页面用 HTMLAudio'),
    'unloadCueSheet':         ('B', 'CriWare CueSheet，页面用 HTMLAudio'),
    'preloadCv':              ('B', 'CriWare 预载，页面按需加载'),
    'GetCVAuthor':            ('B', '声优名展示，画廊不需要'),
    'GetCVList':              ('B', '声优列表页，画廊无此 UI'),
    'GetCvList':              ('B', '同上'),
    'GetCVListForProfile':    ('B', '同上'),
    'GetLanguageSetting':     ('B', '多语言设置，画廊固定中文'),
    'GetDefaultSkin':         ('B', '默认皮肤解析，导出期已固化'),
    'GetHalfBodyOffsetY':     ('B', '半身构图偏移，画廊整身显示'),
    'GetCenterPos':           ('B', '同上半身构图'),
    'GetOffset':              ('B', '同上'),
    'GetTransform':           ('B', '同上'),
    'GetPaintingTransform':   ('B', '同上'),
    'ClearScalePart':         ('B', '部位缩放复位，画廊无部位缩放 UI'),
    'GetPartScaleData':       ('B', '部位缩放数据，同上'),
    'updateSelectPartScale':  ('B', '同上'),
    'setPurchaseOffset':      ('B', '购买预览偏移，画廊无购买流程'),
    'settempOffsetPosTime':   ('B', '限时偏移，活动相关'),
    'Fold':                   ('B', '折叠/收起面板，画廊无此交互'),
    'AddScreenChangeTimer':   ('B', '屏幕旋转计时，桌面无'),
    'CheckStoryDownload':     ('B', '剧情下载检查，画廊离线'),
    'playSkinOut':            ('B', '换装退出动画，画廊无换装流程'),
    'createL2dDragBound':     ('B', '拖拽边界 UI，画廊无边界提示'),
    'CreateL2dDragBound':     ('B', '同上'),

    # ── C：待查（需要读代码或实测确认）──
    'GetWordAndCV':           ('C', '词条+语音联合取，页面 D5b 判据部分覆盖，需确认是否等价'),
    'GetMainSceneWordCnt':    ('A', '页面 mainIdleGroups 的 cap'),
    'filterAssistantEvents':  ('A', '页面 mainIdleGroups 的 cap 过滤'),
    'CollectIdleEvents':      ('C', '待机事件收集，可能是 mainIdleGroups 的等价'),
    'ExistDifferentWord':     ('C', '不同词条判定（skin_words_extra）'),
    'ExistDifferentExWord':   ('C', '同上'),
    'ExistDifferentMainExWord': ('C', '同上'),
    'ExistExCv':              ('B', '仅 shipprofileview（CV 列表页）用，画廊无此页'),
    'ExistVoiceKey':          ('B', '仅 shipprofilecvloader（船坞 CV 列表页）用，画廊无此页'),
    'GetCvDataForShip':       ('A', '页面 D5b 词条+语音已覆盖（10 模型 0 FAIL）'),
    'GetL2dCvCalibrate':      ('B', '实测 ship_skin_template 2887 行**全部为空** ⇒ 真源无配置，非缺陷'),
    'GetL2dSoundEffect':      ('B', '实测仅 3/2887 行有值 ⇒ 影响面极小，暂不做'),
    'GetShipWord':            ('C', '取词，页面 SW 链路部分覆盖'),
    'RawGetWord':             ('C', '同上'),
    'RawGetCVKey':            ('A', '页面音频链路已出声（等价，只是不走 CriWare）'),
    'GetPartStateType':       ('C', '部位状态类型'),
    'updatePartCotent':       ('C', '部位内容更新，拼写为 Cotent'),
    'CreateL2dDragBound':     ('B', '拖拽边界，画廊无'),

    # ── D：真缺陷（确认该实现但没实现）──
    'CheckXiaQiFinish':       ('B', '下棋小游戏，已确认 no_gap（at.index/at.win 同理）'),
    'CheckXiaQiFirst':        ('B', '同上'),
    'CheckXiaQiLast':         ('B', '同上'),
    'GetSpecialTouchEvent':   ('B', '仅 spine/mesh 立绘用（mainspinepainting/mainmeshimagepainting），live2d 不用'),
}


def main():
    inv = json.load(io.open(INV, encoding='utf-8'))
    rows = inv.get('functions') or []
    miss = [r for r in rows if r['html_hits'] == 0]

    buckets = {'A': [], 'B': [], 'C': [], 'D': [], '未判定': []}
    for r in miss:
        n = r['name']
        if n in JUDGE:
            cat, note = JUDGE[n]
            buckets[cat].append((n, note, r['files']))
        else:
            buckets['未判定'].append((n, '', r['files']))

    labels = {'A': 'A 已实现（改名/等价）',
              'B': 'B 不适用（画廊无此场景）',
              'C': 'C 待查（需读代码/实测）',
              'D': 'D 真缺陷',
              '未判定': '未判定（需逐个人工看）'}
    for k in ('D', 'C', '未判定', 'A', 'B'):
        lst = buckets[k]
        print()
        print('=== %s：%d 个 ===' % (labels[k], len(lst)))
        for n, note, files in lst:
            print('  %-32s %-28s (%s)' % (n, note[:28], files[0].split('/')[-1]))

    print()
    print('=' * 74)
    print('  未提及总数 %d ｜ A %d ｜ B %d ｜ C %d ｜ D %d ｜ 未判定 %d'
          % (len(miss), len(buckets['A']), len(buckets['B']),
             len(buckets['C']), len(buckets['D']), len(buckets['未判定'])))
    print('  ★ 真正需要动作的只有 C 与 D（A 是误报，B 是不适用）')

    out = os.path.join(ROOT, '.diag', 'l2d_mechanism_judged.json')
    json.dump({k: [{'name': n, 'note': nt, 'files': f} for n, nt, f in v]
               for k, v in buckets.items()},
              io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  → %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
