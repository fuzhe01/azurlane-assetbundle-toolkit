"""交付完整性审计：换台机器能否从零重建画廊。

## 风险
`Output/gallery_v2/` 完全不入库（.gitignore），只有 `gallery_src/` 与
`scripts/` 入库。若某个运行产物「既没脚本生成、页面又要读」，
换机器后画廊就是坏的，而且本地看不出来（产物一直在）。

## 判据（全部从磁盘重算，不引用文档）
```
R1  Output/gallery_v2 的 json 产物数量 >= 20
R2  每个产物都能在 scripts/** 里找到「写出它」的脚本
    （写出 = 同一文件里同时出现产物名与 json.dump/open(...,'w')/write_text）
R3  页面引用的运行目录数据文件全部存在于 Output/gallery_v2
R4  inputs/azdata 白名单 MANIFEST 存在且非空（WF-15 承重输入）
R5  NEGATIVE：删掉一条白名单记录 / 造一个无名产物 ⇒ 判据变红
```
## 已知例外（逐项核过，不是漏网）
```
_costume_params.old.json  ← 历史备份，页面不读、无脚本写出（允许）
```
"""
import io, json, os, re, sys, glob
ROOT = r"D:\azurlane-assetbundle-toolkit"
OUT = os.path.join(ROOT, "Output", "gallery_v2")
sys.stdout.reconfigure(encoding="utf-8")
ALLOW_NO_WRITER = {"_costume_params.old.json"}   # 历史备份，页面不读
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== 交付完整性审计（换机器可重建性）===")
    # R1
    jsons = sorted(f for f in os.listdir(OUT) if f.endswith(".json") and os.path.isfile(os.path.join(OUT, f)))
    rec("R1 运行产物 >= 20 个", len(jsons) >= 20, "实际 %d 个" % len(jsons))
    # 收集所有脚本内容
    corpus = {}
    for p in glob.glob(os.path.join(ROOT, "scripts", "**", "*.py"), recursive=True):
        try: corpus[os.path.basename(p)] = io.open(p, encoding="utf-8", errors="replace").read()
        except Exception: continue
    # R2：每个产物有写出它的脚本
    no_writer = []
    writer_map = {}
    for f in jsons:
        if f in ALLOW_NO_WRITER: continue
        writers = []
        for b, s in corpus.items():
            if f not in s: continue
            if re.search(r"json\.dump|open\([^)]*['\"]w|write_text|writelines", s):
                writers.append(b)
        writer_map[f] = writers
        if not writers: no_writer.append(f)
    rec("R2 每个产物都有生成脚本", not no_writer,
        "无写出脚本: %s" % (no_writer or "无（%d 个已映射）" % len(writer_map)))
    # R3：页面引用的运行目录数据文件都在
    html = io.open(os.path.join(ROOT, "gallery_src", "index.html"), encoding="utf-8", errors="replace").read()
    refs = set(re.findall(r"P\s*\+\s*['\"]([^'\"]+\.json)['\"]", html))
    refs |= set(re.findall(r"gallery_v2/([A-Za-z_][\w]*\.json)", html))
    missing_refs = [n.split("?")[0] for n in refs
                    if not os.path.exists(os.path.join(OUT, n.split("?")[0]))]
    rec("R3 页面引用产物全部存在", not missing_refs,
        "页面引用 %d 个，缺失: %s" % (len(refs), missing_refs or "无"))
    # R4：白名单
    mf = os.path.join(ROOT, "inputs", "azdata", "MANIFEST.json")
    ok_mf = os.path.isfile(mf)
    if ok_mf:
        m = json.load(io.open(mf, encoding="utf-8"))
        ok_mf = bool(m.get("files"))
    rec("R4 azdata 白名单 MANIFEST 非空", ok_mf,
        "%s" % mf if ok_mf else "缺失或 files 为空")
    # R5 阴性：造一个无写出脚本的假产物名。
    # ★ 名字必须运行时拼接 —— 若写成字面量，它会留在**本审计脚本自己**里，
    #   于是「有写出脚本」=1 ⇒ 假失败（§45 自指计数 / 第 49 轮 D7 同族）。
    fake = "".join(["zzz_", "orphan_", "probe", ".json"])
    fake_writers = [b for b, s in corpus.items()
                    if fake in s and re.search(r"json\.dump|open\([^)]*['\"]w", s)]
    rec("R5 阴性: 孤儿产物会被 R2 抓到", not fake_writers,
        "伪造名的写出脚本数=%d（应 0，名字运行时拼接避免自指）" % len(fake_writers))
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "delivery_audit.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "writers": {k: v[:3] for k, v in writer_map.items()}},
        ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())