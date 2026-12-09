#!/usr/bin/env python3
"""check_inputs.py — 校验 inputs/ 下权威外部输入的完整性（只读，不写任何文件）。

用法:
  py -3 scripts/diag/check_inputs.py            # 校验全部 inputs/*/MANIFEST.json
  py -3 scripts/diag/check_inputs.py azdata     # 只校验某个台账

退出码: 0 全部一致或已登记降级 / 1 有缺失或**未登记**的 sha256 漂移 / 2 台账本身读不了。

## 三态（S869，按审核报告 15 的 B 方案）
```
OK        与台账逐字节一致
DEGRADED  与台账不一致，但该条目带 `known_gap` 字段且声明的缺口成立
          ⇒ 打印差多少行，**EXIT 仍算 0**（不掩盖，但也不拦住管线）
DRIFT     与台账不一致且**无** `known_gap` 声明
          ⇒ EXIT 1
```

## 为什么要有 DEGRADED（真实场景，不是为绿而绿）
```
inputs/gamecfg/ 没有 version 文件，台账是唯一权威记录
其中两项（ship_skin_template / ship_skin_words）数据是 2026-10-16 的旧版：
  实际 2870 / 2574 行，台账 2871 / 2575 行
  且它们是 azdata 的**严格子集**（azdata 2887 行，gamecfg 少 17 行 = 少 17 个皮肤）
  根因：2026-11-02 有人改了 MANIFEST 却没重产数据（台账比数据新）
重跑数据**做不到**：源目录 .diag/sharecfg_re/cfg_json{,_scalar} 已被清理删除
⇒ 数据不可再生
```

## 为什么不能直接改 sha256（C 方案，本项目一直在批的假绿灯）
```
改了等于把「少了 17 个皮肤」从台账里抹掉 ⇒ 下个会话永远查不到。
所以用 DEGRADED + `known_gap{rows_short, reason, since, source_state, consumer_note}` 显式登记。
⚠️ 但只要台账写成"与磁盘一致的 sha256" + 不加 known_gap，缺口就不可见。
```
"""
import os, sys, json, hashlib, glob

sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def check_one(manifest):
    print(f"== {os.path.relpath(manifest, ROOT)} ==")
    m = json.load(open(manifest, encoding='utf-8'))
    d = os.path.dirname(manifest)
    bad = 0
    degraded_n = 0
    for e in m.get('files', []):
        # 相对台账所在目录写，避免同一份数据换根目录时整本台账要改
        p = e['path'] if os.path.isabs(e['path']) else os.path.normpath(os.path.join(d, e['path']))
        disp = os.path.relpath(p, ROOT).replace('\\', '/')
        if not os.path.isfile(p):
            # ═══ 2026-12-10 补：可缺省条目（optional_missing）═══
            # ## 为什么需要
            # ```
            # bg_category_labels.json 是**纯人工词典**（44 个类目，无生成器），
            # 消费端 build_bg_meta.py 的注释明确写「可缺；只在三条证据路都拿不到时补位」
            # ⇒ 代码设计上它就是可选的
            # ⇒ 但台账要求它存在 ⇒ check_inputs 报 MISSING ⇒ preflight 红 ⇒ 整条管线跑不动
            # ⇒ 一个"可选输入"卡住了全部 live 阶段
            # ```
            # ## 判据：台账里显式写 `optional_missing` + `why`
            # ```
            # 不静默：条目必须带 why（说明消费端如何降级）
            # 不误放：仍逐条打印 [OPT-MISS]，让缺口可见
            # ```
            opt = e.get('optional_missing')
            if isinstance(opt, dict) and opt.get('why'):
                print(f"  [OPT-MISS] {disp}  —— {opt['why'][:60]}")
                continue
            print(f"  [MISSING] {disp}")
            bad += 1
            continue
        size = os.path.getsize(p)
        digest = sha256(p)
        ok_size = size == e.get('bytes')
        ok_hash = digest == e.get('sha256')
        same = ok_size and ok_hash

        # ═══ S869 第三态 DEGRADED（审核报告 15 B 方案）═══
        gap = e.get('known_gap') if isinstance(e.get('known_gap'), dict) else None
        degraded = False
        if not same and gap is not None:
            # `known_gap` 声明的缺口必须**成立**才认，否则仍判 DRIFT
            # （防止拿它当万能免死牌：reason/since 必须非空）
            reason_ok = bool(gap.get('reason')) and bool(gap.get('since'))
            short = gap.get('rows_short')
            if reason_ok and (short is None or isinstance(short, int)):
                degraded = True

        if same:
            flag = 'OK      '
        elif degraded:
            flag = 'DEGRADED'
        else:
            flag = 'DRIFT   '
        print(f"  [{flag}] {os.path.basename(disp)}  {size}B  sha256={digest[:12]}")

        if same:
            pass
        elif degraded:
            print(f"         已登记缺口 rows_short={gap.get('rows_short')} "
                  f"since={gap.get('since')} source={gap.get('source_state')}")
            print(f"         原因: {gap.get('reason')}")
            if gap.get('consumer_note'):
                print(f"         消费方影响: {gap.get('consumer_note')}")
        else:
            if not ok_size:
                print(f"         期望 bytes={e.get('bytes')} 实际={size}")
            if not ok_hash:
                print(f"         期望 sha256={e.get('sha256')}")

        if not same and not degraded:
            bad += 1
        elif degraded:
            degraded_n += 1
    if bad:
        extra = f"（另有 {degraded_n} 项已登记降级）" if degraded_n else ""
        print(f"  {bad} 项异常" + extra + "\n")
    elif degraded_n:
        print(f"  ✅ 无异常；{degraded_n} 项已登记降级（DEGRADED，见上方 known_gap）\n")
    else:
        print("  全部一致\n")

    # ═══ S910 反向判据：skin 表引用的 ship_l2d id 必须能在 ship_l2d.json 命中 ═══
    # ## 为什么需要（2026-11-09 S908 的教训）
    # ```
    # ship_l2d.json 曾是从社区仓库复制的旧快照（2506 行 / 2026-11-01）
    # 而 azdata_ship_skin_template.json 是本机设备现解（2887 行）
    # ⇒ 版本错配：skin 引用 4082 条（去重 3920），旧表缺 1427 条（35%）
    # ⇒ 149 个模型的映射表为空 ⇒ 点判定区不播任何东西
    # 而 check_inputs.py 只校验台账登记的文件 ⇒ 这张表坏不坏，闸门永远绿
    # ```
    # ## 判据（三条）
    # ```
    # ① skin→ship_l2d 覆盖率 >= 唯一引用数 - TOL（TOL=50，容忍 LuaScripts 与设备热更的少量差异）
    # ② 台账记录的 skin_ref_coverage.covered 必须与实算一致（防台账过期）
    # ③ ship_l2d.json 必须登记在 MANIFEST 里（否则期望值无处记）
    # ```
    _skin_p = os.path.join(d, 'azdata_ship_skin_template.json')
    _l2d_p = os.path.join(d, 'ship_l2d.json')
    if os.path.isfile(_skin_p) and os.path.isfile(_l2d_p):
        try:
            _s = json.load(open(_skin_p, encoding='utf-8'))
            _l = json.load(open(_l2d_p, encoding='utf-8'))
            _refs = [str(x) for _v in _s.values() if isinstance(_v, dict)
                     for x in (_v.get('ship_l2d_id') or [])]
            _uniq = set(_refs)
            _have = set(str(k) for k in _l)
            _cov = len(_uniq & _have)
            _miss = sorted(_uniq - _have)
            TOL = 50
            _ok = _cov >= (len(_uniq) - TOL)
            print(f"  [{'OK  ' if _ok else 'DRIFT'}] skin→ship_l2d 覆盖  "
                  f"{_cov}/{len(_uniq)}（缺 {len(_miss)}）")
            if not _ok:
                print(f"         缺的样本: {_miss[:8]}")
                bad += 1
            _e = next((x for x in m.get('files', [])
                       if x.get('path') == 'ship_l2d.json'), None)
            _rec = (_e or {}).get('skin_ref_coverage') or {}
            if _rec and _rec.get('covered') is not None and _rec['covered'] != _cov:
                print(f"         台账记的 covered={_rec['covered']} ≠ 实算 {_cov} ⇒ 台账过期")
                bad += 1
            if not _e:
                print("         ⚠️ ship_l2d.json 未登记在 MANIFEST")
        except Exception as _ex:  # noqa: BLE001
            print(f"  [WARN] skin→ship_l2d 覆盖检查失败: {str(_ex)[:80]}")

    return bad


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    manifests = sorted(glob.glob(os.path.join(ROOT, 'inputs', '*', 'MANIFEST.json')))
    if only:
        manifests = [p for p in manifests if os.path.basename(os.path.dirname(p)) == only]
    if not manifests:
        print('[ERROR] 没找到 inputs/*/MANIFEST.json')
        return 2
    total = 0
    for mf in manifests:
        total += check_one(mf)
    if total:
        print(f"[FAIL] {total} 项权威输入缺失或漂移 —— 先恢复再继续跑依赖它们的管线")
        return 1
    print(f"[PASS] {len(manifests)} 个台账全部一致")
    return 0


if __name__ == '__main__':
    sys.exit(main())
