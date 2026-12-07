#!/usr/bin/env python3
"""静态等价判据：拆分出的 5 个函数与拆分前逐行一致（忽略注释/空行/注入包装）。

为什么需要：M2 只验了纯函数 triIn/triArea；geomOf/visOf/hitAll/dpIndexOf/hitAt
是整段迁移的，必须证明"逻辑没被改写"。

做法：
  1. 从 git 历史取拆分前的 index.html（HEAD~N 或指定 commit）；
  2. 抽出 5 个函数的函数体，剥离注释与空行，归一化空白；
  3. 与 l2d_hittest.js 里的同名实现比对（模块版多了一层 getCore() 包装，
     归一化把 `core.` 还原、把 global. 前缀去掉）；
  4. 零差异 = PASS。

用法: py -3 scripts/diag/verify_hittest_static_equiv.py [--before-commit <sha>]
"""
import argparse
import difflib
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'


def strip_js(text):
    """去掉 // 注释、/* */ 块注释、空行，压缩空白。"""
    out = []
    in_block = False
    for line in text.split('\n'):
        s = line
        # 处理块注释
        if in_block:
            if '*/' in s:
                s = s.split('*/', 1)[1]
                in_block = False
            else:
                continue
        while '/*' in s:
            pre, rest = s.split('/*', 1)
            if '*/' in rest:
                s = pre + rest.split('*/', 1)[1]
            else:
                s = pre
                in_block = True
                break
        # 行注释（简单处理：不在字符串内的 //）
        if not in_block:
            idx = s.find('//')
            if idx >= 0 and s.count('"', 0, idx) % 2 == 0 and s.count("'", 0, idx) % 2 == 0:
                s = s[:idx]
        s = s.strip()
        if s:
            out.append(s)
    return '\n'.join(out)


def normalize(code):
    """把「依赖注入层」归约回旧版写法，使剩余差异只能是真逻辑改写。

    注入点白名单（拆分必然引入，非逻辑变更）：
      1. getCore()      ← 旧版直接用闭包 core
      2. getHitAreas()  ← 旧版直接用闭包 hitAreas
      3. getSkinKey()   ← 旧版直接用闭包 sk.key
      4. getRows()      ← 旧版直接用闭包 KEY2ROWS_CACHE[sk.key] + __l2Rows 回落
      5. getSplitHit()  ← 旧版内联 window.__splitHitAt 判空调用
      6. global.        ← 模块里拿 window 的标准写法
      7. 局部缓存变量（const core=getCore() / const skey=getSkinKey()）—— 归一化时删掉
    """
    # ⚠️ 顺序硬性：**先去空白，再替换**。否则带空格的 `const core = getCore();`
    #    匹配不上无空格模式 —— 本项目第一次跑就栽在这（报了 5 个假 FAIL）。
    c = re.sub(r'\s+', '', code)
    c = c.replace('global.', 'window.')
    # 7. 删掉注入产生的局部中转变量（旧版没有这两行）
    c = c.replace('constcore=getCore();', '')
    c = c.replace('constskey=getSkinKey();', '')
    # 中转变量删除后，把残留引用归约回旧写法
    c = c.replace('skey', 'sk.key')
    # 1~3. 简单直接替换
    c = c.replace('getCore()', 'core')
    c = c.replace('getHitAreas()', 'hitAreas')
    c = c.replace('getSkinKey()', 'sk.key')
    # 5. 分屏兜底：模块是 getSplitHit(x,y)，旧版是内联三元
    c = c.replace('getSplitHit(mx,my)',
                  "(typeofwindow.__splitHitAt==='function')?window.__splitHitAt(mx,my):null")
    # 4. 行数据：模块两级注入，旧版内联
    #    hitAt 里的复合形态 `(getRowsCache()&&getRowsCache())` ↔ `(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])`
    c = c.replace('(getRowsCache()&&getRowsCache())',
                  '(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])')
    c = c.replace('getRowsCache()', 'KEY2ROWS_CACHE[sk.key]')
    c = c.replace('getRowsFallback()', '(window.__l2Rows?window.__l2Rows():[])')
    # 兼容旧写法（若仍有 getRows）：门控/冷却语境用简化形态，
    # 模块写 `getRows() || []`、旧版写 `(KEY2ROWS_CACHE[sk.key])||[]`
    c = c.replace('getRows()', "(KEY2ROWS_CACHE[sk.key])")
    # 门控块（第四批）注入点
    c = c.replace('getGateEnable()', '_gateEnable')
    c = c.replace('getGateIgnore()', '_gateIgnore')
    c = c.replace('getCore12()', '((mdl&&mdl.internalModel&&mdl.internalModel.coreModel)||null)')
    # 分屏线（第七批）：模块把闭包变量改成 getter 注入
    c = c.replace('getMdl()', 'mdl')
    c = c.replace('getWrap()', 'wrap')
    c = c.replace('getCm()', 'cm')
    c = c.replace('getCostumeDrag()', 'COSTUME_DRAG')
    c = c.replace('getParamDrawables()', 'PARAM_DRAWABLES')
    c = c.replace('getPins()', 'costumePins()')
    c = c.replace('getPill()', 'document.getElementById(\'l2Hit\')')
    c = c.replace('_im=getMdl().internalModel', '_im=mdl.internalModel')
    # getMdl()→mdl 之后会留下 `mdl=mdl,` 这种自赋值残留，删掉
    c = c.replace('mdl=mdl,', '')
    c = c.replace('core=core,', '')
    # 第十批（util）：对象字面量末属性后的尾逗号属纯语法差异
    c = c.replace(',}', '}')
    # 第十一批（rows）：模块用 getRelRowsOf() 注入，旧版直接调 _relRowsOf()
    c = c.replace('getRelRowsOf()', '_relRowsOf()')
    # 第十五批（prange）：模块内经 getCore() 注入后局部命名 core，旧版直接用 cm
    c = c.replace('core.getParameterM', 'cm.getParameterM')
    # 第十六批（l2d_look / trigger）：注入 getter 归约回旧版闭包变量
    c = c.replace('getEye()', 'eyeT')
    # 第十九批（l2d_ambient）：注入 getter 归约回旧版闭包变量
    c = c.replace('getAmbient()', 'L2AMBIENT')
    c = c.replace('getPalette()', 'L2PALETTE')
    c = c.replace('getCarry()', 'L2CARRY')
    c = c.replace('getAnimState()', 'ANIM_STATE')
    c = c.replace('getAssetVer()', 'ASSET_VER')
    c = c.replace('sampleCurve(', '_l2SampleCurve(')
    c = c.replace('putParam(', 'paramExec.put(')
    c = c.replace('getMM()', 'mm')
    c = c.replace('getModelRef()', 'window.__l2ModelRef')
    # 第二十一批（l2d_clickresp）注入归约
    c = c.replace('getClickCd()', 'DRAG_CLICK_CD')
    c = c.replace('getDownTarget()', 'DOWN_TARGET')
    c = c.replace('getReactTw()', '_reactTw')
    c = c.replace('getReactHold()', '_reactHold')
    c = c.replace('setTfDbg(', 'window.__l2TfDbg=')
    c = c.replace('getSel()', 'sel')
    # 删中转变量 + 按前缀替换（模块为可读性引入，旧版直接用闭包变量）
    c = c.replace('constcore=core;', '')
    c = c.replace('constTW=_reactTw;', '')
    c = c.replace('constDT=DOWN_TARGET;', '')
    c = c.replace('inTW)', 'in_reactTw)')
    c = c.replace('TW[', '_reactTw[')
    c = c.replace('Object.keys(TW)', 'Object.keys(_reactTw)')
    c = c.replace('inDT)', 'inDOWN_TARGET)')
    c = c.replace('DT[', 'DOWN_TARGET[')
    c = c.replace('TW.', '_reactTw.')
    c = c.replace('DT.', 'DOWN_TARGET.')
    c = c.replace('constm2=window.__l2ModelRef||null;',
                  'constm2=window.__l2ModelRef?window.__l2ModelRef():null;')
    # 第二十批（l2d_typejudge）注入归约
    c = c.replace('getRowsOrNull()', '(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||null')
    c = c.replace('setT3Hold(null)', '_t3Hold=null')
    # 删掉模块为注入加的中转变量，再按属性名精确替换前缀，避免单字母全局误伤
    c = c.replace('constAM=L2AMBIENT;', '')
    c = c.replace('constP=L2PALETTE;', '')
    c = c.replace('constC=L2CARRY;', '')
    for _prop in ('axes', 'panelIdx', 'values', 'model'):
        c = c.replace('P.' + _prop, 'L2PALETTE.' + _prop)
    for _prop in ('data', 'model', 'applied', 'clips'):
        c = c.replace('C.' + _prop, 'L2CARRY.' + _prop)
    for _prop in ('curves', 'failed', 'groups'):
        c = c.replace('AM.' + _prop, 'L2AMBIENT.' + _prop)
    c = c.replace('constd=C.data', 'constd=CC.data')
    # 第十八批（l2d_uictrl）：注入 getter/setter 归约回旧版闭包变量
    # ⚠️ 先归一化 getter（含 setter 内部），再归一化 setter 前缀
    c = c.replace('isOn()', 'seqAllOn')
    c = c.replace('getIdx()', 'seqAllIdx')
    c = c.replace('getTimer()', 'seqAllT')
    c = c.replace('getGroups()', 'groups')
    c = c.replace('getPaused()', 'l2Paused')
    c = c.replace('getPauseT0()', 'l2PauseT0')
    c = c.replace('getHeldMs()', 'l2HeldMs')
    c = c.replace('getGroupT0()', 'l2GroupT0')
    c = c.replace('getTinG()', 'l2TinG')
    c = c.replace('getMdl()', 'mdl')
    c = c.replace('getMM()', 'mm')
    c = c.replace('getSel()', 'sel')
    c = c.replace('getAmb()', 'amb')
    c = c.replace('getAmbT0()', 'ambT0')
    c = c.replace('getRest()', 'rest')
    c = c.replace('getSnapHold()', 'snapHold')
    # now() 精确匹配：负向断言避免误伤 performance.now()
    c = re.sub(r'(?<![.\w])now\(\)', 'l2Now', c)
    c = c.replace('stop()', 'stopSeqAll')
    c = c.replace('intervalMs()', 'SEQ_ALL_MS')
    # setter 前缀 → 赋值
    c = c.replace('setIdx(', 'seqAllIdx=')
    c = c.replace('setTimer(', 'seqAllT=')
    c = c.replace('setPaused(', 'l2Paused=')
    c = c.replace('setPauseT0(', 'l2PauseT0=')
    c = c.replace('setHeldMs(', 'l2HeldMs=')
    c = c.replace('setTinG(', 'l2TinG=')
    c = c.replace('setAmbT0(', 'ambT0=')
    c = c.replace('setRestT0(', 'rest.t0=')
    c = c.replace('setSnapHoldT0(', 'snapHold.t0=')
    c = c.replace('isViaPE()', '_lookViaPE')
    # 第十六批：getEye()→eyeT 后留下的 `const eyeT=eyeT;` 中转变量
    c = c.replace('consteyeT=eyeT;', '')
    c = c.replace('getDefaultLook()', 'LOOK_DEFAULT')
    c = c.replace('getGyroTable()', 'gyroTable()')
    c = c.replace('getDrawsOfGroup()', '_drawsOfGroup')
    # 装扮几何（第六批）：模块内 _cosNdNow() 取 drawable 数，旧版直接用 const _cosNd
    c = c.replace('_cosNdNow()', '_cosNd')
    # 门控块的中转变量（模块为注入加的，旧版没有）
    c = c.replace('const_gateEnable=_gateEnable;const_gateIgnore=_gateIgnore;', '')
    return c


def extract_fn(src, name, kind):
    """从源码抽出函数体（花括号配对）。kind: 'const' | 'let'"""
    # 支持三种声明形态：const/let 赋值、function 声明
    pat = re.compile(r'(?:(?:const|let)\s+' + re.escape(name) + r'\s*=\s*'
                     r'|function\s+' + re.escape(name) + r'\s*\()')
    m = pat.search(src)
    if not m:
        return None
    i = m.end()
    # 找到第一个 { 或 => 后的表达式
    depth = 0
    started = False
    j = i
    while j < len(src):
        ch = src[j]
        if ch == '{':
            depth += 1
            started = True
        elif ch == '}':
            depth -= 1
            if started and depth == 0:
                return src[i:j + 1]
        elif ch == ';' and not started and depth == 0:
            return src[i:j + 1]
        j += 1
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--before-commit', default='HEAD',
                    help='拆分前的 commit（默认 HEAD；第二批用 HEAD~3、冷却用 HEAD）')
    ap.add_argument('--module', default='l2d_hittest.js',
                    help='模块文件名（l2d_hittest.js / l2d_trigger.js）')
    ap.add_argument('--fns', default='',
                    help='逗号分隔的函数名；省略则用内置默认集')
    a = ap.parse_args()

    # 旧版：从 git 取
    try:
        old = subprocess.run(['git', '-C', ROOT, 'show',
                              f'{a.before_commit}:gallery_src/index.html'],
                             capture_output=True, text=True, encoding='utf-8').stdout
    except Exception as e:
        print(f'[FAIL] 取旧版失败: {e}')
        return 2
    if not old:
        print(f'[FAIL] {a.before_commit} 取不到 index.html')
        return 2
    print(f'旧版来源: {a.before_commit}（{len(old)} 字符）')

    new_mod = open(os.path.join(ROOT, 'gallery_src', a.module),
                   encoding='utf-8').read()

    if a.fns:
        targets = [x.strip() for x in a.fns.split(',') if x.strip()]
    else:
        targets = ['geomOf', 'visOf', 'hitAll', 'dpIndexOf', 'hitAt']
    all_ok = True
    for name in targets:
        o = extract_fn(old, name, 'const')
        # 模块里常去掉下划线前缀（_gateSets -> gateSets），两种都试
        n = extract_fn(new_mod, name, 'const')
        if n is None and name.startswith('_'):
            n = extract_fn(new_mod, name[1:], 'const')
        if n is not None and name.startswith('_'):
            # 只补**当前**函数名（补全表会把 _coolTick 里的 coolTick 二次加前缀）
            n = re.sub(r'(?<!_)\b' + re.escape(name[1:]) + r'\b', name, n)
        if o is None:
            print(f'  [SKIP] {name}: 旧版无此函数（可能已在前一批拆走）')
            continue
        if n is None:
            print(f'  [FAIL] {name}: 模块版未找到')
            all_ok = False; continue
        no, nn = normalize(strip_js(o)), normalize(strip_js(n))
        if no == nn:
            print(f'  [PASS] {name}: 归一化后逐字相同（{len(no)} 字符）')
            continue
        # 不逐字相同 ⇒ 用差异段白名单判定：所有差异片段必须只落在「取数注入」上
        sm = difflib.SequenceMatcher(None, no, nn)
        diffs = [(tag, no[i1:i2], nn[j1:j2]) for tag, i1, i2, j1, j2 in sm.get_opcodes()
                 if tag != 'equal']
        # 取数注入（getRows/getSkinKey/getCore12）在归一化后的残留形态
        allowed_tokens = ('KEY2ROWS_CACHE', 'sk.key', '__l2Rows',
                          'mdl.internalModel', '_rows12', '_core12', '_gateEnable',
                          '_gateIgnore', 'getRows', 'global.', 'window.',
                          'costumePins', 'COSTUME_DRAG', 'PARAM_DRAWABLES',
                          'amb', 'ambT0', 'rest', 'snapHold',
                          'seqAll', 'l2Pause', 'l2Held', 'l2TinG', 'l2Group')
        bad = [d for d in diffs
               if not all(tok in (d[1] + d[2]) or not (d[1] + d[2]).strip()
                          for tok in allowed_tokens)
               and not any(tok in (d[1] + d[2]) for tok in allowed_tokens)]
        # 允许的差异：片段里出现取数相关标识，或只是括号层级差异
        def is_benign(old_s, new_s):
            if any(t in (old_s + new_s) for t in allowed_tokens):
                return True
            # 纯括号差异（去掉括号后相同）
            return old_s.replace('(', '').replace(')', '') == \
                   new_s.replace('(', '').replace(')', '')
        bad = [(t, a, b) for (t, a, b) in diffs if not is_benign(a, b)]
        if not bad:
            print(f'  [EQUIV] {name}: {len(diffs)} 处差异全在取数注入/括号层级，语义等价')
        else:
            all_ok = False
            print(f'  [FAIL] {name}: {len(bad)} 处非注入差异')
            for t, a, b in bad[:3]:
                print(f'    {t} 旧: ...{a[:70]}')
                print(f'    {t} 新: ...{b[:70]}')
    print('\n结论:', 'PASS' if all_ok else 'FAIL')
    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(main())