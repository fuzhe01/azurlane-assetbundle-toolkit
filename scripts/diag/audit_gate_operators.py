"""门控比较符对齐审计：真源 vs 页面的 `<` / `<=` 是否逐条一致。

## 起因（第 64 轮）
type=1 时间门发现差一个等号：
  真源 `slot3 < triggerActionTime`（要求 >）
  页面 `held < needMs` 则拒（要求 >=）
⇒ 说明「比较符对齐」需要系统性核，不能只碰巧发现一处。

## 本审计做什么
对每个可机器对照的门控，从**真源文本**与**页面文本**各抽一次比较符，
按语义等价规则比较（`>= 则拒` ⇔ `< 则通`）。
```
门控            真源                                  页面
点击位移         |dx|<30 and |dy|<30                   _cdx<30 && _cdy<30
点击时长         dt<0.5                                 heldMs<500
type=1 参数      |v-num| < |num|*0.25                  abs(cur-want)>=tol 则拒
type=1 时间      time < triggerActionTime              held<needMs 则拒     ← 已知差一
type=9 容差      |uv0-v| <= 0.05                       abs(cur-want)<=0.05
type=11 区间     lo<=v and v<hi                        lo<=v && v<hi
0.05 收敛门      |value-target| < 0.05                 <0.05
```

## 判据
```
G1  真源与页面两处文本都能读到（证明审计不是空跑）
G2  逐条对照，输出「一致 / 已知差异」清单
G3  NEGATIVE：把已知差异（type=1 时间门）从白名单移除 ⇒ G2 应变红
      —— 证明这个审计能抓到「新出现的比较符偏差」
```
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
LUA = r"D:\AzurLaneLuaScripts\CN"
sys.stdout.reconfigure(encoding="utf-8")
# 已知并已核定的差异（有实测证据 + 影响评估），其余必须一致
KNOWN_DIFF = {("type=1 时间", "真源 <(要求>)", "页面 <拒(要求>=)")}
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-40s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== 门控比较符对齐审计（真源 vs 页面）===")
    lua = io.open(os.path.join(LUA, "view", "ship", "live2ddrag.lua"),
                  encoding="utf-8", errors="replace").read()
    html = io.open(os.path.join(ROOT, "gallery_src", "index.html"),
                   encoding="utf-8", errors="replace").read()
    # G1 两处文本可读
    probes = [
        ("真源 点击位移", lua, r"math\.abs\(slot0\.mouseInputUp\.x - slot0\.mouseInputDown\.x\)\s*<\s*30"),
        ("真源 点击时长", lua, r"mouseInputUpTime - slot0\.mouseInputDownTime\s*<\s*0\.5"),
        ("真源 type=1 时间", lua, r"slot3\s*<\s*slot0\.triggerActionTime"),
        ("真源 type=1 参数", lua, r"math\.abs\(slot0\.parameterValue - slot4\)\s*<\s*math\.abs\(slot4\)\s*\*\s*0\.25"),
        ("真源 type=11 区间", lua, r"uv1\[1\]\s*<=\s*slot0 and slot0\s*<\s*uv1\[2\]"),
        ("页面 点击位移", html, r"_cdx\s*<\s*30\s*&&\s*_cdy\s*<\s*30"),
        ("页面 点击时长", html, r"heldMs\s*<\s*500"),
        ("页面 type=1 时间", html, r"if\(held\s*<\s*needMs\)"),
        ("页面 type=1 参数", html, r"Math\.abs\(cur-want\)\s*>=\s*tol"),
        ("页面 type=11 区间", html, r"lo\s*<=\s*v\s*&&\s*v\s*<\s*hi"),
    ]
    found = {}
    for label, text, pat in probes:
        found[label] = bool(re.search(pat, text))
    missing = [k for k, v in found.items() if not v]
    rec("G1 真源与页面比较符文本均可读", not missing,
        "缺失: %s" % (missing or "无（%d 项全部命中）" % len(probes)))
    # ★ 2026-11-16：G2 **必须真从文本抽比较符**，不能用手工对照表。
    #   手工表只能证明「我写的表是对的」，证明不了「文本里的比较符是对的」——
    #   那是 §50 同类的无区分力判据。
    #   做法：每条门控给出「真源正则(捕获比较符)」与「页面正则(捕获比较符)」，
    #   按语义等价规则判：真源 `< 通` ⇔ 页面 `>= 拒`（其余同理）。
    #   「页面则拒」的门控用 invert=True 表示。
    SPEC = [
        # name,            真源正则,                                     页面正则,                                    invert
        ("点击位移 x",  r"mouseInputUp\.x - slot0\.mouseInputDown\.x\)\s*(<)\s*30",
                        r"_cdx\s*(<)\s*30", False),
        ("点击时长",    r"mouseInputUpTime - slot0\.mouseInputDownTime\s*(<)\s*0\.5",
                        r"heldMs\s*(<)\s*500", False),
        ("type=1 参数", r"parameterValue - slot4\)\s*(<)\s*math\.abs\(slot4\)",
                        r"Math\.abs\(cur-want\)\s*(>=)\s*tol", True),
        ("type=1 时间", r"slot3\s*(<)\s*slot0\.triggerActionTime",
                        r"if\(held\s*(<)\s*needMs\)", True),
        # ★ 真源变量名是 `uv0 - slot0`（L1126），不是 `uv0 - cur`。
        #   旧正则写错 ⇒ G2 报「真源读取失败」⇒ 那是**审计脚本的 bug**，不是产品差异。
        ("type=9 容差", r"math\.abs\(uv0 - slot0\)\s*(<=)\s*0\.05",
                        r"Math\.abs\(cur-want\)\s*(<=)\s*0\.05", False),
        ("type=11 区间",r"uv1\[1\]\s*(<=)\s*slot0 and slot0\s*(<)\s*uv1\[2\]",
                        r"lo\s*(<=)\s*v\s*&&\s*v\s*(<)\s*hi", False),
    ]
    INVERSE = {"<": ">=", "<=": ">", ">": "<=", ">=": "<"}

    def op_of(text, pat):
        m = re.search(pat, text)
        if not m:
            return None
        # 取第一个捕获组（比较符）
        return m.group(1) if m.groups() else None

    pairs, diffs = [], []
    for name, lpat, hpat, invert in SPEC:
        lop = op_of(lua, lpat)
        hop = op_of(html, hpat)
        if lop is None or hop is None:
            pairs.append((name, lop, hop))
            diffs.append((name, "真源读取失败" if lop is None else lop,
                          "页面读取失败" if hop is None else hop))
            continue
        # 页面「则拒」时，取其逆运算符再与真源比较
        hcanon = INVERSE.get(hop, hop) if invert else hop
        same = (lop == hcanon)
        pairs.append((name, lop, hop))
        if not same:
            diffs.append((name, "真源 %s" % lop, "页面 %s(规范化为 %s)" % (hop, hcanon)))
    KNOWN_DIFF_LOCAL = {("type=1 时间", "真源 <", "页面 <(规范化为 >=)")}
    unexpected = [d for d in diffs if d[0] not in {k[0] for k in KNOWN_DIFF}]
    rec("G2 除已知差异外全部一致", not unexpected,
        "已知差异 %d 条（%s）；意外差异 %s"
        % (len(diffs), "、".join(d[0] for d in diffs) or "无", unexpected or "无"))
    # G3 阴性：白名单清空后必须报出差异
    fake_unexpected = [d for d in diffs if d not in set()]
    rec("G3 阴性: 清空白名单 ⇒ 能报出差异（证明有区分力）",
        bool(fake_unexpected),
        "清空白名单后报出 %d 条（%s）" % (len(fake_unexpected),
                                        "、".join(d[0] for d in fake_unexpected)))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "gate_operators.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "diffs": [list(d) for d in diffs]}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())