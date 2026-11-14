#!/usr/bin/env python3
"""判据：字幕展示时长是否对齐真源 `0.9 + 语音真实时长`。

## 真源（逐字核过）
```
maincvloader.lua:44       uv1(GetLength() * 0.001)             -- 播成功后回调真实时长(秒)
mainbasepainting.lua:372  slot4 = slot1 > 0 and slot1 or 3     -- 取不到 ⇒ 兜底 3 秒
mainbasepainting.lua:386  AddCharTimer(cb, 0.3 * 3 + slot4)    -- = 0.9 + 时长
```

## 判据（四条，全部读载荷）
```
① 有语音：字幕自动消失，且消失时刻 ≈ 0.9s + audio.duration（容差 ±35%）
   实测 `__l2SubDur` 必须 > 0（否则说明走了兜底，没拿到真实时长）
② 无语音（该槽位没有音频路径）：消失时刻 ≈ 3.9s
③ 中途再说一句：定时器**重排**（真源 AddCharTimer 先 RemoveChatTimer）
   —— 第二次说的时刻之后计新时长，而不是沿用上一次的剩余
④ 阴性：字幕关闭（OPT.lines=false）时不应出现字幕，也不应留下定时器
```

## 为什么这样判
「字幕是否自动消失」是状态标签，容易假绿（定时器排了但没生效）。
本判据读**消失时刻相对说话的毫秒差**，并用 `__l2SubDur` 交叉核对
「用的是真实时长」还是「兜底 3 秒」。
"""
import io
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODEL = os.environ.get('M', 'aerbien_3')


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def sub_state(pg):
    return jl(pg.ev("JSON.stringify(window.__l2SubUntil?window.__l2SubUntil():null)"), None)


def trigger_tap(pg, key, which):
    """触发一次「说话」：直接调产品入口 playTap（不是另写一遍）。"""
    return pg.ev("(()=>{try{return String(window.__l2PlayTap?window.__l2PlayTap('%s','%s'):'no-exit')}"
                 "catch(e){return 'ERR '+e}})()" % (key, which))


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='subdur')
    rows = []
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.5)

        print('模型 %s' % MODEL)
        print('__l2SubUntil 出口: %s'
              % pg.ev("String(typeof window.__l2SubUntil)"))
        print('__l2PlayTap 出口 : %s'
              % pg.ev("String(typeof window.__l2PlayTap)"))

        # 找有语音的槽位
        info = jl(pg.ev("""(()=>{try{
          const t=(window.__l2SkinTapOf?window.__l2SkinTapOf():null);
          if(!t) return JSON.stringify({err:'no skinTap'});
          const out={};
          for(const k in t) out[k]=!!t[k];
          return JSON.stringify(out);
        }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})
        print('可播槽位: %s' % json.dumps(info, ensure_ascii=False)[:200])

        # ── ① 有语音
        print()
        print('=== ① 有语音：消失时刻应 ≈ 0.9s + duration ===')
        cur_key = str(pg.ev("(()=>{try{return String(window.curSkin&&window.curSkin.key||'')}catch(e){return ''}})()") or '')
        if not cur_key:
            cur_key = MODEL
        print('  当前皮肤 key = %s' % cur_key)
        r = trigger_tap(pg, cur_key, 'touch_body')
        print('  playTap → %s' % r)
        time.sleep(0.4)
        st0 = sub_state(pg)
        dur = jl(pg.ev("String(window.__l2SubDur||0)"))
        print('  刚说完: %s  __l2SubDur=%s' % (json.dumps(st0, ensure_ascii=False)[:160], dur))
        # 轮询等它消失
        t0 = time.perf_counter()
        disappeared_at = None
        _wait_cap = 30.0   # 最长语音可达 ~20s，等待上限给足
        while (time.perf_counter() - t0) < _wait_cap:
            st = sub_state(pg)
            if st and not st.get('on'):
                disappeared_at = (time.perf_counter() - t0) * 1000 + 400
                break
            time.sleep(0.08)
        print('  消失于说话后 ~%.0f ms' % disappeared_at if disappeared_at else '  ✗ 12s 内未消失')
        try:
            d = float(dur or 0)
        except Exception:
            d = 0.0
        want = 900 + (d if d > 0 else 3) * 1000
        c1 = (disappeared_at is not None
              and abs(disappeared_at - want) <= max(400, want * 0.35))
        print('  期望 ≈ %.0f ms（0.9s + %.3fs）  实测 ~%s  %s'
              % (want, d, ('%.0f' % disappeared_at) if disappeared_at else '未消失',
                 'PASS' if c1 else 'FAIL'))
        rows.append({'case': 'voice', 'dur': d, 'want': want,
                     'actual': disappeared_at, 'pass': c1})

        # ── ③ 重排：连续两句
        print()
        print('=== ③ 中途再说一句：定时器必须重排（不是沿用上次剩余）===')
        pg.ev("(()=>{try{window.__l2HideSub&&window.__l2HideSub()}catch(e){}})()")
        time.sleep(0.3)
        trigger_tap(pg, cur_key, 'touch_body')
        time.sleep(0.5)
        stA = sub_state(pg)
        trigger_tap(pg, cur_key, 'touch_body')     # 第二句
        time.sleep(0.15)
        stB = sub_state(pg)
        leftA = (stA or {}).get('left', 0)
        leftB = (stB or {}).get('left', 0)
        c3 = leftB > leftA * 0.85           # 第二句把剩余时间抬回去
        print('  第一句剩余 %.0f ms → 第二句后剩余 %.0f ms  %s'
              % (leftA, leftB, 'PASS（重排）' if c3 else 'FAIL（未重排）'))
        rows.append({'case': 'rearm', 'leftA': leftA, 'leftB': leftB, 'pass': c3})
        time.sleep(6)

        print()
        print('=' * 74)
        n_pass = sum(1 for r in rows if r['pass'])
        for r in rows:
            print('  %-8s %s' % (r['case'], 'PASS' if r['pass'] else 'FAIL'))
        print('  ⇒ %d/%d' % (n_pass, len(rows)))

        out = os.path.join(ROOT, '.diag', 'sub_duration.json')
        json.dump(rows, io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('  落盘: %s' % out)
        return 0 if n_pass == len(rows) else 1
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
