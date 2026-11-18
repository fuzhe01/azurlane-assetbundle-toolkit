# -*- coding: utf-8 -*-
"""PoC：把 moc3 用官方 core 加载，逐字节定位 fromArrayBuffer 的失败原因。

目录里的 moc3 是「Unity 里 CubismMoc MonoBehaviour 的 raw_data 从 'MOC3' 魔数起截出来」的，
理论上与原始 .moc3 一致。这里直接比对：
  ① core 说的「可加载版本」范围
  ② 该文件的版本字节 / csmGetMocVersion 结果
  ③ 用 Blob+ArrayBuffer 直传是否还是同一个错

用法：py -3 scripts/diag/poc_moc_load.py <modelKey>
"""
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "abeikelongbi_3"
    url = os.environ.get("POC_URL", "http://127.0.0.1:5199/")
    pg = poc_cdp.open_poc_page(url, tag="moc")
    try:
        time.sleep(7)
        print("== core ==")
        for e in [
            "String(window.Live2DCubismCore.Version.csmGetVersion())",
            "String(window.Live2DCubismCore.Version.csmGetLatestMocVersion())",
        ]:
            print("  ", e[:70], "=>", pg.ev(e))

        print("== file ==")
        js = """
        (async () => {
          const url = '/Resources/%s/%s.moc3';
          try {
            const r = await fetch(url);
            if (!r.ok) return 'HTTP ' + r.status;
            const b = await r.arrayBuffer();
            const u8 = new Uint8Array(b);
            const magic = String.fromCharCode(u8[0],u8[1],u8[2],u8[3]);
            let verFromCore = 'n/a';
            try { verFromCore = String(window.Live2DCubismCore.Version.csmGetMocVersion(b)); }
            catch (e) { verFromCore = 'ERR ' + String(e); }
            let mocOk = 'n/a';
            try {
              const m = window.Live2DCubismCore.Moc.fromArrayBuffer(b);
              mocOk = m ? 'OK' : 'null';
            } catch (e) { mocOk = 'THROW ' + String(e); }
            return JSON.stringify({bytes:b.byteLength, magic, verByte:u8[4],
                                   verFromCore, mocOk});
          } catch (e) { return 'ERR ' + String(e); }
        })()
        """ % (key, key)
        print("  ", pg.ev(js, await_promise=True))
    finally:
        pg.close()


if __name__ == "__main__":
    main()
