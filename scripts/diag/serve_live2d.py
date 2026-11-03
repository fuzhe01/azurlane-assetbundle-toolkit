# -*- coding: utf-8 -*-
"""本地 Live2D 目视页服务器（8777）。

用途：让 `Output/l2d_visual.html` 里以相对路径加载的 model3.json / moc3 / 贴图 / physics3 /
motion3 资源全部可访问——只靠 `SimpleHTTPRequestHandler` 会因两类请求 404 而黑屏，
故在 do_GET 里做了两处 rewrite：

① pixi 把 model3 的完整 URL（**含文件名**）当成资源 base 目录，于是请求形如
   `.../<dir>/<name>.model3.json/<res>`；把它 rewrite 回真实资源 `.../<dir>/<res>`。
② 对以 '/' 结尾、去掉斜杠后是真实文件的请求退回 serve 该文件，避免尾斜杠 404。

一键启动：`py -3 scripts/diag/serve_live2d.py`（根目录 = **本仓库的 `Output/`**，端口 8777）。
如需可靠重启 + 自验证，见同目录 `ensure_server_l2d.py`；无头验证播放见 `vis_auto_l2d.py`。

🔴 2026-11-04 修正（§206 仓库分叉事故）：
  本文件曾硬编码 `os.chdir(r'D:\Azur Lane Assets\Output')` —— **旧副本路径**。
  ⇒ 本仓库的服务器脚本服务的却是旧副本产物，导致「改了但页面没变化」整整一天查不出。
  现改为经 `scripts/paths.py` 推导根目录（环境变量 `AL_ASSETS_ROOT` 优先，
  其次由本文件位置推导），**任何会话运行它都只会服务自己所在的那个仓库**。
  判据：`py -3 scripts/diag/diag_server_correct.py --port 8791`（逐文件比对返回字节数）。
"""
import os
import sys
import re
import http.server
import threading

# 经正规入口推导本仓库根（不写死盘符，见 scripts/paths.py 的优先级说明）
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import paths as P                                    # noqa: E402

os.chdir(P.OUT)                                      # 服务器根 = 本仓库 Output/

# 打印实际服务的根，便于当场核对（这行信息是排查分叉的判据）
print(f'[serve_live2d] root = {P.OUT}', flush=True)
print(f'[serve_live2d] repo = {P.ROOT}', flush=True)

# 匹配 `.../<dir>/<name>.model3.json/<res>`，取其 <dir> 前缀 + <res>
MODEL3_AS_DIR = re.compile(r'/([^/]+\.model3\.json)/(.+)$')


class Handler(http.server.SimpleHTTPRequestHandler):
    """① pixi 把 model3 的完整 URL(含文件名)当资源 base 目录 -> rewrite 到真实资源;
       ② 对以 '/' 结尾/对应文件存在的请求退回 serve 该文件，避免尾斜杠 404."""

    def do_GET(self):
        p = self.path.split('?', 1)[0]
        # ① `.../<dir>/<name>.model3.json/<res>` -> `.../<dir>/<res>`
        mr = MODEL3_AS_DIR.search(p)
        if mr:
            rw = p[:mr.start()] + '/' + mr.group(2)
            if os.path.isfile(self.translate_path(rw)):
                self.path = rw
                super().do_GET()
                return
        # ② 带尾斜杠、去斜杠后是文件 -> serve 该文件
        if p.endswith('/'):
            fp = self.translate_path(p[:-1])
            if os.path.isfile(fp):
                self.path = p[:-1]
        super().do_GET()


httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 8777), Handler)
httpd.serve_forever()
