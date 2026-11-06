#!/usr/bin/env python3
"""§392 修「等回待机组」判据：等 `cur` 变化不够，必须等**动作队列真正空闲**。

## 决定性证据（本轮实测，推翻我 §387 的"过渡帧"假设）
```
我的独立探针（新 profile，多等 2 秒）：
  播 touch_idle11 后：as={"n":1, "keys":["ButtHeart1"], "butt":12}
  等回 idle 后再读：  {"butt":12, "v":**12**, constWins:**5**, pinsSkipIdleCurve:5}
  ⇒ **产品是对的，pin 生效，v=12**

verify_heart_not_pinned 读到：{"v":**4.2167**, "pin":12, "cur":"idle"}
  且「两次采样完全相同」⇒ 稳定在 4.2167 ⇒ **不是过渡帧！**
```

## 真根因
```
`cur` 变成 'idle' 时，`motionManager` 队列里**还有一项没跑完**（实测 qlen=2）
⇒ 那个还在播的 motion **带着 ButtHeart1 曲线**（0→4→8→12 的某点）
⇒ 值被曲线驱动到 4.2167，pin 尚未接管
⇒ 我的独立探针多等了 2 秒 ⇒ 队列跑空 ⇒ pin 赢 ⇒ v=12
```

**⇒ §387 的「等值稳定」不够**：4.2167 确实"稳定"，但那是因为**曲线正停在那个值**
   （曲线把值推到某点后短暂不动），不是 pin 的稳定态。

## 修法（等队列空闲，不等 cur）
```
判据：`motionManager.state.playing === false` 且 `_motionQueue` 长度为 0
     （或直接看 `state.currentPriority === 0`）
⇒ 队列真空闲后，才读参数值
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'

OLD = '''    deadline = time.time() + 30
    cur = ''
    while time.time() < deadline:
        s = snap('wait-idle')
        cur = str(s.get('cur') or '')
        if cur and cur != a.on and ('idle' in cur or 'main' in cur or 'home' in cur):
            break
        time.sleep(0.8)'''

NEW = '''    # 🔴 2026-11-07（§392）**等 `cur` 变化不够，必须等动作队列真正空闲**
    #    ## 决定性证据（推翻我 §387 的「过渡帧」假设）
    #    ```
    #    独立探针多等 2 秒后：{"butt":12, "v":**12**, constWins:5}  ⇒ 产品是对的
    #    本探针读到：{"v":**4.2167**, "pin":12, "cur":"idle"} 且**两次采样完全相同**
    #    ⇒ 稳定在 4.2167 ⇒ **不是过渡帧**
    #    ```
    #    ## 真根因
    #    ```
    #    `cur` 变 'idle' 时队列里还有一项在跑（实测 qlen=2）
    #    ⇒ 那个 motion **带着 ButtHeart1 曲线**（0→4→8→12 的某点）
    #    ⇒ 值被曲线驱动到 4.2167，pin 尚未接管
    #    ⇒ 多等 2 秒后队列跑空 ⇒ pin 赢 ⇒ v=12
    #    ```
    #    ## 判据：等 `playing===false` 且队列空
    deadline = time.time() + 30
    cur = ''
    idle_since = None
    while time.time() < deadline:
        st = ev(\"\"\"(()=>{try{
          const m=window.__l2ModelRef(); const mm=m.internalModel.motionManager;
          const s2=mm.state||{};
          let qlen=0;
          try{ const q=mm._motionQueue; if(q&&q._motions) qlen=q._motions.length; }catch(e){}
          return JSON.stringify({cur:String(s2.currentGroup||''),
            playing:!!s2.playing, prio:s2.currentPriority, qlen});
        }catch(e){return 'ERR';}})\"\"\", 25)
        try:
            d = json.loads(st) if isinstance(st, str) and st.startswith('{') else {}
        except Exception:
            d = {}
        cur = str(d.get('cur') or '')
        in_idle = bool(cur) and cur != a.on and ('idle' in cur or 'main' in cur or 'home' in cur)
        quiet = (not d.get('playing')) and (d.get('qlen') or 0) == 0 and (d.get('prio') or 0) <= 1
        if in_idle and quiet:
            break
        if in_idle and idle_since is None:
            idle_since = time.time()
        # 进待机组但队列长期不空（12 秒）⇒ 也放行，让判据暴露
        if idle_since is not None and time.time() - idle_since > 12:
            print(f'  ⚠️ 进待机组 12 秒后队列仍未空（qlen={d.get("qlen")} playing={d.get("playing")} prio={d.get("prio")}）')
            break
        time.sleep(0.6)'''

OLD2 = '''    print(f'  实际回待机组: cur={cur}')'''
NEW2 = '''    print(f'  实际回待机组: cur={cur}  队列已空闲')'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '队列已空闲' in text:
        print('⊘ 已修')
        return 0
    if OLD not in text:
        print('✗ 锚点1 不存在')
        return 1
    if OLD2 not in text:
        print('✗ 锚点2 不存在')
        return 1
    nl = '\r\n' if '\r\n' in text else '\n'
    text = text.replace(OLD, NEW.replace('\n', nl), 1).replace(OLD2, NEW2, 1)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())