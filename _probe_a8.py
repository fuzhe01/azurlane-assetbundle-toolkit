import json, os, glob, collections
rows = json.load(open(".diag_pose_scan.json", encoding="utf8"))
pose_set = {r["b"] for r in rows if r.get("pose_ctrl")}
base = r"Output\Live2D"
stat = collections.Counter()
detail = []
for r in rows:
    b = r["b"]
    d = os.path.join(base, b)
    if not os.path.isdir(d): stat["no_outdir"] += 1; continue
    po = 0; mo = 0; pm = 0
    c = collections.Counter()
    for f in glob.glob(os.path.join(d, "motion", "*.motion3.json")):
        try: j = json.load(open(f, encoding="utf8"))
        except Exception: stat["badjson"] += 1; continue
        for cu in j.get("Curves", []):
            t = cu.get("Target")
            if t == "PartOpacity": po += 1; c["po_modelset"] = 1
            elif t == "Model": mo += 1; c["mo_modelset"] = 1
            elif t == "Parameter": pm += 1
    has_po = po > 0
    has_pc = b in pose_set
    stat[f"poseCtrl={has_pc}|partOpacity={has_po}"] += 1
    detail.append(dict(b=b, pc=has_pc, po=po, mo=mo, pm=pm))
print("== cross tab: CubismPoseController x PartOpacity曲线 ==")
for k, v in sorted(stat.items()): print(f"  {v:4d}  {k}")
print()
print("== 有 PoseCtrl 但无 PartOpacity 的模型 ==")
x = [d["b"] for d in detail if d["pc"] and d["po"] == 0]
print(len(x), x[:30])
print()
print("== 无 PoseCtrl 但有 PartOpacity 的模型数 ==")
y = [d["b"] for d in detail if (not d["pc"]) and d["po"] > 0]
print(len(y))
json.dump(detail, open(".diag_pose_partop.json","w",encoding="utf8"), ensure_ascii=False)
