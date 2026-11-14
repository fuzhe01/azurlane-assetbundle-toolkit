#!/usr/bin/env python3
"""L5 listener_data 判据（真源 `onListenerEvent`，live2ddrag.lua:121-203）。

## 真源逐字
```lua
onListenerEvent(ch, ev):
    if listenerType == ch then                       -- 通道匹配
        if getChangeCheckName(ch, ev) then           -- 该通道只有一个合法匹配名
            for ent in listenerChange:               -- ent = [mode, [names], value]
                if table.contains(ent[2], 匹配名) then
                    if ent[1] == uv0 then v = 本行.parameterTargetValue + ent[3]  -- 相对
                    elseif ent[1] == uv1 then v = ent[3] end                    -- 绝对
                    v = fixParameterTargetValue(v, 本行.range, ...)
                    **slot0:setTargetValue(v)**       -- ★ 写**本行自己的参数**
                end
            end
        end
    end

getChangeCheckName(ch, ev):                          -- live2ddrag.lua:215-233
    ch==1 (ON_ACTION_PLAY)        ⇒ ev.action           动作名
    ch==2 (ON_ACTION_DRAG_CLICK)  ⇒ ev.draw_able_name   区名
    ch==3 (ON_ACTION_CHANGE_IDLE) ⇒ ev.idle             idle 号
    其他（4/5/6/7）              ⇒ nil
```

## ★★ 最容易搞反的一点（本轮踩到）
```
change[i] = [mode, [names], value]
                ↑        ↑       ↑
             写入模式  触发条件  写入值

「names」是**匹配名**（什么时候触发），**不是写入目标**。
写入目标永远是**本行自己的 `param`**（真源 `slot0:setTargetValue`）。
```

## 判据
```
K1  通道匹配 + 匹配名命中 ⇒ 本行 param 被写成 change 的值
K2  通道不匹配 ⇒ 本行 param 不变（阴性）
K3  匹配名不命中 ⇒ 本行 param 不变（阴性）
K4  值是**精确**等于 change 的 value（不是近似）
```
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
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-34s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def wait_ready(pg):
    for _ in range(45):
        time.sleep(1.0)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
            time.sleep(2.5)
            return True
    return False


def pick(cfg):
    """找一个 listener 行：有 param、change 里有一条 mode=2（绝对值）、value 在 range 内。

    优先选**自己模型的 param 存在**且 value 与初始值不同的，方便判定。
    """
    LD = os.path.join(ROOT, 'Output', 'Live2D')
    best = None
    for m, rs in cfg.items():
        if not isinstance(rs, list) or not os.path.isdir(os.path.join(LD, m)):
            continue
        for r in rs:
            ld = r.get('listener_data')
            if not isinstance(ld, dict) or not r.get('param'):
                continue
            for ent in (ld.get('change') or []):
                if not (isinstance(ent, list) and len(ent) >= 3):
                    continue
                mode, names, val = ent[0], ent[1], ent[2]
                if mode != 2:                       # 只用绝对值项，便于精确比对
                    continue
                if not isinstance(names, list) or not names:
                    continue
                if not isinstance(val, (int, float)):
                    continue
                # ★★ 2026-11-15：**value 必须可区分**。
                #   第一版选到 aersasi_3 的 value=0.0 ⇒ 写 0 与「没写」完全无法区分
                #   （探针读到 None 也分不清是没记录还是写了 0）⇒ K1/K2/K4 全部失去区分力。
                #   要求：|val| > 0.05 且 与该行 start_value 相差 > 0.05。
                if abs(float(val)) <= 0.05:
                    continue
                _sv = r.get('start_value')
                if isinstance(_sv, (int, float)) and abs(float(_sv) - float(val)) <= 0.05:
                    continue
                rng = r.get('range')
                if isinstance(rng, list) and len(rng) == 2:
                    if not (rng[0] <= val <= rng[1]):
                        continue
                best = (m, r['param'], int(ld.get('type')), int(mode),
                        str(names[0]), float(val), r.get('draw'))
                break
            if best:
                break
        if best:
            break
    return best


def main():
    print('=== L5 listener_data 判据 ===')
    cfg = json.load(io.open(os.path.join(
        ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))
    smp = pick(cfg)
    if not smp:
        rec('K1 listener 写入', None, '找不到合适样本')
        return 1
    m, param, ltype, mode, trig, val, draw = smp
    print('  样本: %s / %s  listener.type=%d  param=%s' % (m, draw, ltype, param))
    print('  触发条件: 通道%d 匹配名="%s"  ⇒ 写入 %s = %s'
          % (ltype, trig, param, val))

    pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1400, 1000), tag='l5lsn')
    try:
        if not wait_ready(pg):
            rec('K1 listener 写入', None, 'not ready')
            return 1
        # ★★ 2026-11-15：**披获 `paramExec.put` 记实参**，不靠 `__l2CommitLast`。
        #   `__l2CommitWatch` 是页面自己的采样集，从对外设置后并不保证下一帧就被读，
        #   实测它反复为 None（与产品无关，是读数时机问题）。
        #   直接在 put 上挂一层记录实参 ⇒ 看到的就是产品真正传的东西。
        pg.ev("""(()=>{try{
          const pe=window.__l2ParamExecRef();
          if(!pe || pe.__l5hooked) return 'already';
          const orig=pe.put.bind(pe);
          window.__l5put=[];
          pe.put=(pid,v,prio,blend,delay)=>{
            try{ window.__l5put.push([String(pid), +(+v).toFixed(6), prio]); }catch(e){}
            return orig(pid,v,prio,blend,delay);
          };
          pe.__l5hooked=true; return 'ok';
        }catch(e){return String(e)}})()""")

        def seen():
            """返回最后一次写该参数的值（来自 put 实参）。"""
            r = pg.ev("JSON.stringify((window.__l5put||[]).filter(x=>x[0]===%s).slice(-1))"
                      % json.dumps(param))
            try:
                lst = json.loads(r) or []
                return lst[-1][1] if lst else None
            except Exception:
                return None

        def clear_log():
            pg.ev("try{window.__l5put=[];}catch(e){}")

        def call(ch, name):
            js = ("(()=>{try{const f=window.__l2ListenerApply;"
                  "if(!f)return JSON.stringify({err:'no-exit'});"
                  "return JSON.stringify(f(%d,{actionName:%s,draw:%s,param:%s,idle:1}));}"
                  "catch(e){return JSON.stringify({err:String(e)})}})()"
                  % (ch, json.dumps(name), json.dumps(name), json.dumps(param)))
            return pg.ev(js)

        # K1：通道匹配 + 名字命中
        r = call(ltype, trig)
        time.sleep(0.4)
        v1 = seen()
        ok1 = (v1 is not None and abs(float(v1) - val) < 1e-4)
        rec('K1 命中 ⇒ 本行 param 被写', ok1,
            'ret=%s  %s=%s（期望 %s）' % (str(r)[:30], param, v1, val))

        # K2 阴性：通道不匹配
        clear_log()
        other = 3 if ltype != 3 else 1
        call(other, trig)
        time.sleep(0.3)
        call(other, '__nomatch__')
        time.sleep(0.3)
        v2 = seen()
        rec('K2 阴性(通道不匹配)', v2 is None,
            '用通道%d 调用后未写该参数（last=%s）' % (other, v2))

        # K3 阴性：名字不命中
        clear_log()
        r3 = call(ltype, '__definitely_not_in_names__')
        time.sleep(0.4)
        v3 = seen()
        rec('K3 阴性(名字不命中)', 'false' in str(r3).lower(),
            'ret=%s（期望 false）；%s=%s' % (str(r3)[:24], param, v3))

        # K4：精确值
        rec('K4 值是精确的', ok1, '%s 实测 %s vs change 值 %s' % (param, v1, val))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    print()
    print('=' * 74)
    n_ok = sum(1 for r in ROWS if r['ok'] is True)
    n_bad = sum(1 for r in ROWS if r['ok'] is False)
    n_na = sum(1 for r in ROWS if r['ok'] is None)
    print('  通过 %d / 失败 %d / N/A %d' % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, '.diag', 'l5_listener.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())