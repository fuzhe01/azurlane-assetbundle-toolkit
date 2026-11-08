#!/usr/bin/env python3
"""S760 更新平滑层帧率判据：从「dt≈帧间隔」改为「dt==固定步长」。

## 为什么必须改（S759 实测）
```
改了固定步长后，验收脚本报：
  ❌ 集成 dt ≈ 实测帧间隔 → dt=16.667 gap=300 ratio=0.06
  ❌ 集成 dt 不是硬编码 16.7/20 → dt=16.667
⇒ **判据过时了**（它按"真实经过时间"写的）
⇒ 这正是本项目的教训：「修好一个行为后，要回头检查依赖旧行为的判据是否过期」
```

## 新判据（按真源 fixedDeltaTime 语义）
```
① **dt 必须 == FIXED_DT_MS（16.667）** ⇒ 固定步长生效
② **realDt ≈ 实测帧间隔** ⇒ 诊断字段正确，且**不参与推进**
③ **低帧率下 elapsed 推进慢于真实时间** ⇒ 这是**真源行为**（不是 bug）
   判据：真实经过 T ms，elapsed ≈ (T/帧间隔) × 16.667
   例：T=300ms、帧间隔 300ms ⇒ 1 帧 ⇒ elapsed ≈ 16.667
④ **到达 dur 所需的真实时间 ≈ dur/16.667 × 帧间隔**
   例：dur=1500ms、帧间隔 300ms ⇒ 90 帧 ⇒ 真实 27 秒
   ⇒ 所以 headless 验收必须用**时长覆盖拉长**（不是改 dt）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_smooth_framerate.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S760' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """    print('  集成 dt = %s；实测帧间隔 = %s' % (dt, gap))
    if isinstance(dt, (int, float)):
        ratio = float(dt) / gap if gap else 0
        chk('集成 dt ≈ 实测帧间隔（⇒ 用的是真实经过时间，与真源语义等价）',
            0.4 <= ratio <= 2.5, 'dt=%s gap=%s ratio=%.2f' % (dt, gap, ratio))
        # 反向：不能是硬编码小值
        chk('集成 dt 不是硬编码 16.7/20（那会在低帧率下推进过慢）',
            not (15 <= float(dt) <= 21), 'dt=%s' % dt)
    else:
        chk('能读到集成 dt', False, 'shadow 无 dt 字段')"""

    NEW = """    print('  集成 dt = %s；realDt = %s；mode = %s；实测帧间隔 = %s'
          % (dt, sd.get('realDt'), sd.get('mode'), gap))
    # ═══ 🔴 S760 判据更新：从「dt≈帧间隔」改为「dt==固定步长」（按真源）═══
    # ## 为什么必须改（S759 实测）
    # ```
    # 改固定步长后旧判据报红：
    #   ❌ 集成 dt ≈ 实测帧间隔 → dt=16.667 gap=300 ratio=0.06
    #   ❌ dt 不是硬编码 16.7/20 → dt=16.667
    # ⇒ 判据过时（它按"真实经过时间"写的）
    # ⇒ 这正是本项目教训：「修好行为后要检查依赖旧行为的判据是否过期」
    # ```
    # ## 新判据（真源 fixedDeltaTime 语义）
    if isinstance(dt, (int, float)):
        # ① 固定步长
        chk('集成 dt == 固定步长 16.667ms（真源 Time.fixedDeltaTime 语义）',
            abs(float(dt) - 16.6667) < 0.01, 'dt=%s' % dt)
        # ② realDt 应接近帧间隔（诊断正确且不参与推进）
        rd = sd.get('realDt')
        if isinstance(rd, (int, float)) and gap:
            chk('realDt ≈ 实测帧间隔（诊断字段正确，**不参与推进**）',
                0.4 <= (float(rd) / gap) <= 2.5,
                'realDt=%s gap=%s ratio=%.2f' % (rd, gap, float(rd) / gap))
        else:
            chk('能读到 realDt', False, 'realDt=%s' % rd)
        # ③ mode 标记
        chk('mode == "fixed"', sd.get('mode') == 'fixed', sd.get('mode'))
        # ④ 低帧率下 elapsed 推进慢于真实时间（**真源行为**，不是 bug）
        el = sd.get('elapsed')
        exp = (gap / 16.6667) * 16.6667 if gap else None   # 每帧只推进 16.667
        if isinstance(el, (int, float)) and gap:
            # 经过一个帧间隔，elapsed 应 ≈ 16.667（而非 ≈ gap）
            chk('低帧率下 elapsed 只推进一个固定步长（**真源会变慢**）',
                float(el) < gap * 0.5,
                'elapsed=%s gap=%s（若 elapsed≈gap 说明仍在用真实 dt）'
                % (el, gap))
    else:
        chk('能读到集成 dt', False, 'shadow 无 dt 字段')"""

    if OLD not in t:
        print('FAIL: 判据块锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 打印段也要加 realDt
    t = t.replace("""    print('  shadow:', str(sh)[:200])""",
                  """    print('  shadow:', str(sh)[:260])""", 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())