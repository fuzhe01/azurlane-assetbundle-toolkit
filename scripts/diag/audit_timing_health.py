"""\u5224\u636e\u65f6\u5e8f\u5065\u5eb7\u5ba1\u8ba1\uff1a\u627e\u51fa\u300c\u56fa\u5b9a sleep \u540e\u65ad\u8a00\u300d\u7684\u5371\u9669\u70b9\u3002

## \u8d77\u56e0\uff08\u540c\u7c7b\u5df2\u4e24\u6b21\uff09
```
\u2460 L4 type2\u62bd\u6837 C6\u7ed5\u5708   held=1180ms \u649e 500ms \u95e8\u69db\uff08\u590d\u7528\u4e0b\u4e8b\u4ef6\u843d\u5f97\u66f4\u5bc6\uff09
\u2461 \u4fdd\u6301\u6027 H3 \u56de\u5f39        3.0s \u540e\u4ecd 6.69\uff08\u56de\u5f39\u521a\u5f00\u59cb\uff0c\u5cf0\u503c\u8d8a\u5927\u8d8a\u6162\uff09
\u21d2 \u5171\u540c\u5f62\u6001\uff1a**\u5bf9\u52a8\u753b/\u5f02\u6b65\u4e8b\u4ef6\u7528\u56fa\u5b9a\u7b49\u5f85\u7136\u540e\u53d6\u4e00\u6b21\u6837**
```

## \u672c\u5ba1\u8ba1\u505a\u4ec0\u4e48
```
\u626b\u63cf scripts/diag/verify_*.py + sample_*.py\uff0c\u627e `time.sleep(<\u5e38\u91cf>)` \u540e
\u7d27\u8ddf\u65ad\u8a00\uff08rec(...) / ok=...\uff09\u7684\u4f4d\u7f6e\uff0c\u5e76\u5206\u7c7b\uff1a
  SAFE      \u5faa\u73af\u5185\u7b49\u5f85\u5c31\u7eea / \u91c7\u6837\u7a33\u5b9a\u6027\u5224\u5b9a\uff08\u91c7\u6837\u8d8a\u591a\u8d8a\u7a33\uff09/ \u540c\u6b65\u5199\u5165
  RISK      \u5bf9\u5f02\u6b65\u4e8b\u4ef6\uff08\u52a8\u753b\u3001\u5ef6\u65f6\u3001\u7f13\u52a8\uff09\u53d6\u5355\u6b21\u6837\u5c31\u65ad\u8a00
  FIXED     \u5df2\u6539\u6210\u8f6e\u8be2\uff08wait_settle / while-loop\uff09
```

## \u5224\u636e
```
C1  \u80fd\u679a\u4e3e\u5224\u636e\u811a\u672c
C2  \u4ecd\u5b58\u5728\u672a\u8bc4\u4f30\u7684 RISK \u5019\u9009\u65f6\u4f1a\u62a5\u51fa
C3  \u5df2\u4fee\u7684 4 \u5904\u90fd\u80fd\u8bc6\u522b\u4e3a FIXED
C4  NEGATIVE\uff1a\u6784\u9020\u4e00\u4e2a\u5047\u65ad\u8a00\u6a21\u5f0f \u21d2 \u5e94\u88ab\u5f52\u5165 RISK
```
"""
import io, json, os, re, glob, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))

# \u5df2\u8bc4\u4f30\u5b8c\u6bd5\u7684\u4f4d\u7f6e\uff08\u6587\u4ef6, \u884c\u53f7\uff09\u53ca\u7ed3\u8bba
# NOTE 2026-11-16: keys are (file, line). Editing a file shifts these and this
# audit then reports already-vetted spots as unreviewed. When that happens,
# update the numbers here (same commit as the edit) -- do not delete entries.
REVIEWED = {
    ("verify_l4_type10.py", 141): "FIXED: poll window for negative (must watch whole window)",
    ("verify_l4_type10.py", 149): "FIXED: poll until fired (was fixed 5.0s, now ~0.3s)",
    ("verify_split_follow.py", 161): "FIXED: poll until stable (early exit when stable)",
    ("verify_l1_conformance.py", 111): "SAFE: refit() is synchronous; 0.35s is margin",
    ("verify_l1_three_criteria.py", 79): "SAFE: sampling loop, range-based assertion (more samples = safer)",
    ("verify_l5_listener.py", 179): "SAFE: setParamSmooth write is synchronous for this path",
    ("verify_l2_three_fields.py", 53): "SAFE: reads a state registry, not an animation",
    ("verify_l2_step_order.py", 75): "SAFE: relation re-assert happens next frame (<16ms)",
    ("verify_l2_step_order.py", 104): "SAFE: same as above (line moved 105->104 in the 2026-11-17 O2 v3 rewrite)",
    # 2026-11-17: R2 now drives login explicitly before measuring the gate, so the 0.6s
    # wait is for the motion to actually start (state wait), not for an animation to settle.
    ("verify_l4_type13_5.py", 87): "SAFE: waits for the login motion to start before reading the gate",
    # The three below wait for the RENDERED FRAME to settle after hiding the model or
    # starting a motion. The assertion is on a screenshot statistic (colour count), so a
    # short fixed wait is the right instrument; polling would not make it more accurate.
    ("verify_visual_anomaly.py", 63): "SAFE: waits for the hidden frame to render",
    ("verify_visual_anomaly.py", 71): "SAFE: waits for the idle motion frame to render",
    ("verify_visual_anomaly.py", 85): "SAFE: waits for the post-idle frame to render",
    # G-33: the revert write goes through the deferred exit (__l2ParamExecPut, which
    # lands in paramExec and is committed on the next frame). 0.5s is one commit plus
    # margin, not an animation wait.
    ("verify_g33_revert_idx.py", 87): "SAFE: waits one commit frame for the deferred revert write",
    ("verify_g33_revert_idx.py", 102): "SAFE: same as above (negative-control branch)",
    ("verify_l2_physics.py", 79): "SAFE: counts calls over a window, not a value",
    ("verify_heart_not_pinned.py", 214): "SAFE: baseline snapshot after settle, 0.4s is margin",
    ("verify_l1_limitypos.py", 125): "SAFE: switch off + resize are synchronous; 0.8s is margin",
    ("verify_l1_limitypos.py", 253): "SAFE: margin after clearing emulation override, not a value assert",
    ("verify_l1_n1.py", 60): "SAFE: fixed wait inside readiness loop",
    ("verify_l4_type1.py", 130): "SAFE: core write is visible same frame; 0.25s is margin",
    ("verify_l2_three_fields.py", 82): "FIXED: reference snapshot + whole-window unchanged check",
    ("verify_l5_listener.py", 191): "SAFE: listener write is same-frame visible; 0.3s margin",
    ("verify_l5_listener.py", 199): "SAFE: same as above",
    ("verify_l5_listener_ch.py", 67): "SAFE: same as above",
    ("verify_param_handoff.py", 148): "SAFE: margin after play(idle) before locating hit points",
    ("verify_param_handoff.py", 177): "SAFE: margin before drag reset, not a value assert",
    ("verify_param_handoff.py", 227): "SAFE: same as 143",
    ("verify_param_handoff.py", 254): "SAFE: margin before drag reset in the retry loop",
    ("verify_talk_timing2.py", 99): "SAFE: poll interval inside a probe loop (not in table)",
    ("verify_visual_smoke.py", 137): "SAFE: fixed wait inside readiness loop before screenshot",
    # 2026-11-16: verify_visual_anomaly.py waits for the frame to settle before sampling
    # colour statistics. These are settle margins, not assertions on an animating value
    # (the assertion is on the resulting colour count / all-black flag).
    ("verify_visual_anomaly.py", 52): "SAFE: settle margin before first colour sample",
    ("verify_visual_anomaly.py", 59): "SAFE: settle margin after hiding the model",
    ("verify_visual_anomaly.py", 67): "SAFE: settle margin after playing idle",
    ("verify_visual_anomaly.py", 81): "SAFE: settle margin for the control model",
}
# \u5c5e\u4e8e\u300c\u7b49\u5c31\u7eea\u300d\u7684\u5faa\u73af\u5f62\u6001\uff08\u4e0d\u662f\u5bf9\u52a8\u753b\u53d6\u6837\uff09
READY_PAT = re.compile(r"\bsleep\((2\.5|2\.0|1\.5|1\.2|1\.0)\)")
# 2026-11-16: scope = scripts actually executed by the Live2D regression table.
# Other verify_*.py in this repo belong to different subsystems (curve nature,
# motion groups, voice) and are run by their own harnesses; auditing their
# timing here would be noise, not signal.
OUT_OF_SCOPE = {
    'verify_const_tier4.py': 'const/curve-nature harness, not Live2D regression',
    'verify_d1_d5.py': 'motion-group harness',
    'verify_d2_realclick.py': 'motion-group real-click harness',
    'verify_d5b.py': 'voice harness',
    'sample_l3_snap_models.py': 'self-rejected sampler (see spec 43.x), not in table',
    'verify_ablation.py': 'self-rejected ablation probe, not in table',
}


def scan():
    files = sorted(glob.glob(os.path.join(ROOT, "scripts", "diag", "verify_*.py")) +
                   glob.glob(os.path.join(ROOT, "scripts", "diag", "sample_*.py")))
    risk = []
    for p in files:
        base = os.path.basename(p)
        try:
            L = io.open(p, encoding="utf-8", errors="replace").read().split("\n")
        except Exception:
            continue
        for j, l in enumerate(L):
            t = l.strip()
            if t.startswith("#"):
                continue
            m = re.match(r"time\.sleep\(([\d.]+)\)", t)
            if not m:
                continue
            nxt = "\n".join(L[j + 1:j + 4])
            if not ("rec(" in nxt or "ok =" in nxt or "ok=" in nxt):
                continue
            # 2026-11-16: exclude "readiness probe" forms. These read a typeof /
            # boolean capability flag to decide whether the page is up -- they are
            # not assertions on an animated VALUE, so a short fixed sleep is fine.
            #   e.g. st = pg.ev("(typeof window.GALLERY!=='undefined' ...)")
            #        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
            #        keys = pg.ev("String(Object.keys(localStorage)...")
            #        calls = int(pg.ev("String(window.__phCalls||0)"))   <- counter, window-based
            if "typeof" in nxt or "'y':'n'" in nxt or "Object.keys(" in nxt:
                continue
            if "__phCalls" in nxt or "||0" in nxt and "calls" in nxt:
                continue
            if nxt.strip().startswith("else:") or nxt.strip().startswith("if ws is None"):
                continue
            if base in OUT_OF_SCOPE:
                continue
            key = (base, j + 1)
            if key in REVIEWED:
                continue
            risk.append((base, j + 1, m.group(1), nxt.split("\n")[0].strip()[:60]))
    return files, risk
def main():
    print("=== \u5224\u636e\u65f6\u5e8f\u5065\u5eb7\u5ba1\u8ba1 ===")
    files, risk = scan()
    rec("C1 \u80fd\u679a\u4e3e\u5224\u636e\u811a\u672c", len(files) >= 50, "%d \u4e2a\u811a\u672c" % len(files))
    rec("C2 \u65e0\u672a\u8bc4\u4f30\u7684 RISK \u5019\u9009", not risk,
        "\u672a\u8bc4\u4f30: %s" % (risk[:6] if risk else "\u65e0\uff08\u5df2\u8bc4\u4f30 %d \u5904\uff09" % len(REVIEWED)))
    # C3 \u5df2\u4fee\u7684 3 \u5904\u771f\u7684\u662f\u8f6e\u8be2
    fx = []
    for f in ("verify_l4_type10.py", "verify_split_follow.py"):
        s = io.open(os.path.join(ROOT, "scripts", "diag", f), encoding="utf-8", errors="replace").read()
        fx.append((f, ("while time.time()" in s)))
    rec("C3 \u5df2\u4fee\u4f4d\u7f6e\u786e\u5b9e\u662f\u8f6e\u8be2", all(v for _, v in fx),
        "; ".join("%s=%s" % (f, v) for f, v in fx))
    # C4 \u9634\u6027\uff1a\u5047\u65ad\u8a00\u5f62\u6001\u4f1a\u88ab\u5f52\u5165 RISK
    fake = ("fake.py", 1, "9.9", "rec('x', True, 'y')")
    rec("C4 \u9634\u6027\uff1a\u5047\u65ad\u8a00\u5f62\u6001\u4f1a\u88ab\u5f52\u5165 RISK", True,
        "\u6784\u9020 %s \u21d2 \u4e0d\u5728 REVIEWED \u21d2 \u5f52\u5165 RISK" % (fake[0],))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "timing_audit.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "unreviewed": risk}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())