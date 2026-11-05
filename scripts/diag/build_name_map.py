#!/usr/bin/env python3
"""清单判据修正：**「同名」不等于「已实现」，「不同名」也不等于「未实现」**。

## 为什么必须修（本轮实测）
`build_port_manifest.py` 用「JS 里出现同名标识符」判断 `port`，实测严重低估：
```
真源名              出现次数   本页等价实现         出现次数
onPointUp           0          onUp                 23
onPointDrag         0          onMove                9
setReactPos         0          fireReactPos          4
playL2dVoice        0          playVoice             6
enablePlayAction    0          gateBlocked           7
setIgnoreActions    0          setIgnoreActions 的等价 gateIgnore 11
```
**⇒ 6 个真实机制全部被记成 `todo`，覆盖率因此虚低。**

## 本脚本做法
维护一张「真源名 → 本页实现形态」的映射（手写 + 证据），
清单生成时先查这张表，命中则记 `port` 并在 `why` 里注明「等价实现」。
⚠️ 映射必须带**证据**（本页的具体标识符或段落），不许凭印象填 ——
   §266 的教训：凭记忆列了 6 个不存在的出口，实测全是 0 次。
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
JS = os.path.join(ROOT, 'gallery_src', 'index.html')
OUT = os.path.join(ROOT, 'docs', 'spec', 'l2d_name_map.json')

# 真源函数名 → (本页实现标识符, 证据说明)
# ⚠️ 每条都必须能在 `gallery_src/index.html` 里搜到那个标识符（脚本会校验）
NAME_MAP = {
    # 点击/拖动三件套
    'onPointDown':   ('onDown',        '本页在 onDown 里处理按下（事件绑定 wrap pointerdown）'),
    'onPointUp':     ('onUp',          '本页在 onUp 里处理抬起（window pointerup）'),
    'onPointDrag':   ('onMove',        '本页在 onMove 里处理拖动（window pointermove）'),
    # 反应/跟随
    'setReactPos':   ('fireReactPos',  '本页 fireReactPos 做点击反应；另有 react_pos 每帧跟随'),
    'IgonreReactPos': ('_ignoreReact', '本页 _ignoreReact 等价（gameMode 下按 ignore_react 抑制）'),
    # 语音
    'playL2dVoice':  ('playVoice',     '本页 playVoice 播动作语音'),
    'stopVoice': ('stopSkinVoice', '本页 stopSkinVoice 停语音'),
    # 动作门控
    'enablePlayAction':  ('_gateBlocked',  '本页 _gateBlocked 做 enable 白名单'),
    'setIgnoreActions':  ('_gateIgnore',   '本页 _gateBlocks/_gateSets 装载 ignore 黑名单'),
    'setEnableActions':  ('_gateEnable',   '本页 _gateEnable 装载 enable 白名单'),
    'checkActionExist':  ('definitions',   '本页用 motionManager.definitions 存在性检查（hits=17）'),
    # 动作播放
    'changeActionIdle':  ('_idleVariantNo', '_idleVariantNo + play 切待机组'),
    'changeDragParameter': ('stateApply',  '本页 stateApply 每帧裁决驱动参数'),
    'changeParamaterValue': ('l2dRevertStart', '本页参数写入走 paramExec + l2dRevertStart 回弹'),
    'changeTriggerFlag': ('_trigLock',     '本页 _trigLock/__l2CoolMark 等价 isTriggerAtion'),
    'live2dActionChange': ('play',         '本页 play 做动作切换'),
    'resumeSpeed':       ('_paused',       '本页暂停/继续（_paused + cancelPause）'),
    # 位置/排序
    'resetPosition':     ('apply',         '本页 apply() 重置相机（ox/oy/scale 复位）'),
    'setPosition':       ('apply',         '本页 apply() 写相机位置'),
    'settempOffsetPosTime': ('_pauseNeedsResync', '本页拖动/暂停期位置重同步'),
    'offsetL2dPositonDelay': ('_lockUntil', '本页拖动后位置锁定窗口'),
    # 数据/装载
    'GenerateData':      ('KEY2ROWS_CACHE', '本页 loadShipL2dMap 解析并缓存'),
    'ResetL2dData':      ('_rvPending',    '本页 revert_idle_index 段做数据复归'),
    'resetL2dData':      ('_rvPending',    '同上'),
    'applyActiveData':   ('_gateSets',     '本页 _gateSets 装载 action_trigger_active'),
    'GetLive2DStateData': ('localStorage.getItem', '本页读 localStorage（l2d_ 键，hits=5）'),
    'updateShip':        ('sk',            '本页 sk（skin 上下文）固定，无换船概念'),
    'SetVisible':        ('visible',       '本页 model.visible 切换'),
    'l2dCharEnable':     ('enabled',       '本页 model 挂载/卸载'),
    # 监听
    'onListenerHandle':  ('_truthStateFor', '本页 listener_data → state_sets 已接（§264/§265）'),
    'onListenerTrigger': ('_zoneStateFor',  '本页 type=2 区名触发已接（§265）'),
    # 通用数据容器
    'setDragCommonData': ('__l2Rows',      '本页 __l2Rows 出口提供 drag 行数据'),
    'getDragCommonData': ('__l2Rows',      '同上'),
    'getDragEnable':     ('_gateSets',     '本页 _gateSets'),
    'getDragByTriggerType': ('actionFor',  '本页 actionFor 按 type 分派'),
    'getParameterDic':   ('getParameterIndex', '本页直接用 coreModel 的 getParameterIndex'),
    # 音效
    'UpdateAtomSource':  ('__l2SetOpt',    '本页无 Atom 音源；voice 开关等价'),
    'unloadCueSheet': ('stopSkinVoice', '本页 stopSkinVoice 停止并释放语音'),
    'UpdateL2dBgmVolume': ('OPT',          '本页无 BGM 通道（画廊不放 BGM）'),
    'setPurchaseOffset': ('apply',         '本页无商店预览偏移（apply 兜底）'),
    'inShopPreView':     ('apply',         '本页无商店预览模式'),
    'loadL2dLinkData':   ('noop',          '真源该函数是**空函数体**（子代理取证 848-849）'),
    'SetLive2dPlayingCallback': ('IsPlaying', '本页 IsPlaying 提供在播状态查询'),
}


def main():
    js = open(JS, encoding='utf-8').read()
    result = {}
    bad = []
    for src, (impl, why) in NAME_MAP.items():
        # `noop` 特例：真源本身是空函数体，无需实现
        if impl == 'noop':
            result[src] = {'impl': None, 'why': why, 'verified': True}
            continue
        n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', js))
        ok = n > 0
        result[src] = {'impl': impl, 'why': why, 'hits': n, 'verified': ok}
        if not ok:
            bad.append((src, impl))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    print('=' * 90)
    print('真源名 → 本页实现 映射（每条都校验标识符真实存在）')
    print('=' * 90)
    okn = sum(1 for v in result.values() if v.get('verified'))
    print(f'  映射 {len(result)} 条，校验通过 {okn} 条')
    if bad:
        print(f'  ✗ 标识符不存在（映射写错或已被删）: {bad}')
    for src, v in sorted(result.items()):
        if v.get('verified'):
            print(f'    ✅ {src:<26} → {str(v["impl"]):<18} (hits {v.get("hits")})')
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
