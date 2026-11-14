#!/usr/bin/env python3
"""S749 健壮 HTTP 服务器：捕获 ConnectionResetError，**绝不因客户端断连而退出**。

## 🔴 决定性根因（服务器日志实测）
```
Exception occurred during processing of request from ('127.0.0.1', 49728)
ConnectionResetError: [WinError 10054] 远程主机强迫关闭了一个现有的连接
  File "http/server.py", line 976, in copyfile
    shutil.copyfileobj(source, outputfile)
  File "socketserver.py", line 842, in write
    self._sock.sendall(b)
⇒ Chrome 传大文件（38MB motion_curve_sets.json）时断连
⇒ 裸 `python -m http.server` 未捕获 ⇒ **进程退出** ⇒ 后续步骤全部 chrome-error
⇒ **这才是 WF-16 间歇中断的真正根因**（不是单线程！）
```

## 而项目自己的 `_gallery_server.py` **已经有**这个处理
```
L171  daemon_threads = True
L173  def handle_error(self, request, client_address)
L185      if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, ...
L188      super().handle_error(request, client_address)   # 其它异常才上报
⇒ 所以正确做法是**用它**，而不是裸 `python -m http.server`
```

## 本脚本
```
复用 `_gallery_server.py` 的 handle_error 语义，在指定端口起一份健壮服务器：
  · daemon_threads = True（主线程退出时线程不阻塞）
  · handle_error 里忽略 ConnectionReset/Aborted/BrokenPipe
  · allow_reuse_address
⇒ 用法：python scripts/diag/serve_robust.py 8778
```
"""
import http.server
import os
import socket
import socketserver
import sys
import threading
import time

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
SERVE_ROOT = os.path.join(ROOT, 'Output')

# 与项目 _gallery_server.py 的白名单一致（S749：只忽略"客户端走了"，其余照报）
IGNORE = (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)


_LOG_PATH = os.path.join(ROOT, '.diag', 'serve_robust.log')


def _log(msg):
    """S755 落盘日志（下次死因可查）。失败也绝不抛。"""
    try:
        with open(_LOG_PATH, 'a', encoding='utf-8') as f:
            f.write('[%s] %s\n' % (time.strftime('%H:%M:%S'), str(msg)[:300]))
    except Exception:
        pass


# ═══ 2026-11-14：Content-Type 表（补 mimetypes 不认识的后缀）═══
#
# 实测 Python 3.15 `mimetypes.guess_type('x.ogg')` 返回 **None**，.moc3 也一样。
# 没有 Content-Type 时浏览器全靠 sniffing，音频解码器选择不稳定，
# 且 `SimpleHTTPRequestHandler.guess_type` 会把未知类型当 `application/octet-stream`
# 或干脆不发 —— 传输层判据 T2/T3 会判失败。
_EXTRA_CTYPE = {
    '.ogg': 'audio/ogg',
    '.mp3': 'audio/mpeg',
    '.m4a': 'audio/mp4',
    '.wav': 'audio/wav',
    '.moc3': 'application/octet-stream',
    '.motion3.json': 'application/json',
    '.model3.json': 'application/json',
    '.physics3.json': 'application/json',
    '.pose3.json': 'application/json',
    '.json': 'application/json',
    '.js': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.html': 'text/html; charset=utf-8',
    '.txt': 'text/plain; charset=utf-8',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.webp': 'image/webp',
}


def _ctype_for(path):
    """按后缀给 Content-Type。先查自建表（含 .motion3.json 这类复合后缀），
    再退回标准库。找不到返回 None（不硬塞 octet-stream，让嗅探兜底）。"""
    import mimetypes
    import os as _os
    p = str(path).split('?')[0].split('#')[0].lower()
    for suf in ('.motion3.json', '.model3.json', '.physics3.json', '.pose3.json'):
        if p.endswith(suf):
            return _EXTRA_CTYPE[suf]
    ext = _os.path.splitext(p)[1]
    if ext in _EXTRA_CTYPE:
        return _EXTRA_CTYPE[ext]
    ct, _ = mimetypes.guess_type(p)
    return ct


class RobustHandler(http.server.SimpleHTTPRequestHandler):

    # ═══ 2026-11-14：给**所有**响应补 `Accept-Ranges: bytes` ═══
    # 为什么钩在 end_headers：`SimpleHTTPRequestHandler.send_head()` 内部就调用了
    # `end_headers()`，在它返回之后再 `send_header` 一律发不出去
    # （实测：外部补的 Accept-Ranges 恒为空 ⇒ ogg 的 duration 恒 null）。
    # ⚠️ 必须是**实例属性**：写成类属性会跨请求污染（一个请求发过 Range header，
    #   后面的请求就再也不补了 —— 实测第一版就是类属性，导致只有第一次生效）。

    def send_header(self, keyword, value):
        if str(keyword).lower() == 'accept-ranges':
            self._sent_ranges = True
        return super().send_header(keyword, value)

    def end_headers(self):
        try:
            if not getattr(self, '_sent_ranges', False):
                super().send_header('Accept-Ranges', 'bytes')
                self._sent_ranges = True
            # ═══ 2026-11-14：补 Content-Type ═══
            # ## 为什么必须补
            # `mimetypes` 认识 .json，但**不认识 .ogg / .moc3 / .motion3.json 之外的
            # 自定义后缀**，而 Python 3.15 的 guess_type 对 .ogg 也返回 None（实测）。
            # 结果：所有响应 `Content-Type` 为空 ⇒ 浏览器靠 sniffing 猜 ⇒
            #   ① 音频解码器选择不稳定  ② `.moc3` 可能被当文本  ③ 缓存行为的启发式全乱。
            # 传输层体检 `verify_transport.py` 的 T2/T3 会抓这个（业务判据永远抓不到）。
            if not getattr(self, '_sent_ctype', False):
                ct = _ctype_for(getattr(self, 'path', '') or '')
                if ct:
                    super().send_header('Content-Type', ct)
                    self._sent_ctype = True
        except Exception:
            pass
        return super().end_headers()
    def log_message(self, fmt, *args):
        pass                      # 静默（WF-16 跑 19 步时日志会撑爆）

    # ═══ S755 所有对外方法都包 try/except（不只是 handle_one_request）═══
    def handle_one_request(self):
        try:
            super().handle_one_request()
        except IGNORE:
            self.close_connection = True
        except BaseException as e:
            _log('req-err %s: %s' % (type(e).__name__, str(e)[:120]))
            self.close_connection = True

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except IGNORE:
            raise
        except BaseException as e:
            _log('copyfile-err %s: %s' % (type(e).__name__, str(e)[:120]))
            raise

    # ═══ 2026-11-14：**补 HTTP Range 支持**（Python 3.15 的 SimpleHTTPRequestHandler 不含）═══
    #
    # ## 为什么必须补
    # 没有 Range 响应头时，Chromium 对 ogg/vorbis **无法 seek** ⇒ `audio.duration` 返回
    # `null`/`Infinity` ⇒ 页面拿不到字幕时长（真源 `maincvloader.lua:44` 的 `GetLength()`
    # 就是靠这个）。实测：`readyState=4` 但 `duration=null`，`Accept-Ranges` 为空。
    #
    # ## 附带收益
    # 音频 seek、大文件流式加载、`<video>` 拖动进度都依赖它。
    #
    # ## 实现口径（只处理单区间，够用且不引入复杂边界）
    # · 支持 `bytes=start-end` / `bytes=start-` / `bytes=-suffix`
    # · 非法或不支持 ⇒ 回 200 全量（与无 Range 时行为一致，不会更差）
    # · 响应必须带 `Accept-Ranges: bytes`，否则浏览器仍可能不 seek
    def send_head(self):
        rng = self.headers.get('Range')
        if not rng:
            # 无 Range：沿用父类。⚠️ 不能在这里 send_header —— 父类 send_head 内部
            # 已经 end_headers()，事后补的 header 发不出去（实测 Accept-Ranges 恒空）。
            # 改由 end_headers 钩子统一补（见下面 send_header/end_headers 覆写）。
            return super().send_head()
        import os as _os
        import re as _re
        path = self.translate_path(self.path)
        if _os.path.isdir(path):
            return super().send_head()
        try:
            size = _os.path.getsize(path)
        except OSError:
            return super().send_head()
        m = _re.match(r'bytes=\s*(\d*)\s*-\s*(\d*)\s*$', rng)
        if not m or (not m.group(1) and not m.group(2)):
            return super().send_head()
        if m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        else:
            suffix = int(m.group(2))
            start = max(0, size - suffix)
            end = size - 1
        if start >= size or start > end:
            self.send_response(416)
            self.send_header('Content-Range', 'bytes */%d' % size)
            self.end_headers()
            return None
        end = min(end, size - 1)
        length = end - start + 1
        try:
            f = open(path, 'rb')
        except OSError:
            return super().send_head()
        try:
            f.seek(start)
        except Exception:
            f.close()
            return super().send_head()
        self.send_response(206)
        self.send_header('Content-Type', self.guess_type(path))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
        self.send_header('Content-Length', str(length))
        self.end_headers()
        # 只回这一段：用包装限制读取长度
        class _Sliced:
            def __init__(self, fp, n):
                self.fp = fp; self.left = n
            def read(self, amt=-1):
                if self.left <= 0: return b''
                if amt is None or amt < 0 or amt > self.left: amt = self.left
                d = self.fp.read(amt)
                self.left -= len(d)
                return d
            def close(self):
                try: self.fp.close()
                except Exception: pass
        self._ranged_file = _Sliced(f, length)
        return self._ranged_file


    def finish(self):
        try:
            super().finish()
        except BaseException:
            pass

    def handle(self):
        try:
            super().handle()
        except BaseException as e:
            _log('handle-err %s: %s' % (type(e).__name__, str(e)[:120]))


class RobustServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, IGNORE):
            return                # 客户端主动断连 ⇒ **不算错误，不退出**
        super().handle_error(request, client_address)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8778
    root = sys.argv[2] if len(sys.argv) > 2 else SERVE_ROOT
    handler = lambda *a, **kw: RobustHandler(  # noqa: E731
        *a, directory=root, **kw)
    srv = RobustServer(('127.0.0.1', port), handler)
    print('[serve_robust] %s  ->  %s' % ('http://127.0.0.1:%d' % port, root),
          flush=True)
    # ═══ 🔴 S756 心跳日志：每 5s 一次，用来定位"服务器何时/是否被外部杀死" ═══
    # 依据：S755 实测 `serve_robust.log` **为空**（⇒ 非异常退出），进程消失
    #   ⇒ 说明被**外部杀死**（候选：某探针的 `kill_tree` 用 taskkill /T /F 杀整棵树）
    #   ⇒ 心跳能给出"活了多久"这个判据
    import threading as _th

    def _heartbeat():
        n = 0
        while True:
            time.sleep(5)
            n += 1
            _log('heartbeat #%d pid=%d' % (n, os.getpid()))
    _th.Thread(target=_heartbeat, daemon=True).start()
    # ═══ S755 主循环：**任何异常都不退出**（否则 WF-16 中途失去服务器）═══
    # 依据（S754/S750）：DETACHED 启动后服务器仍在 WF-16 运行中死亡
    #   ⇒ 不是被父进程带走，是真崩了 ⇒ 必须把 serve_forever 包起来重启
    while True:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            _log('KeyboardInterrupt ⇒ 正常退出')
            break
        except BaseException as e:
            _log('serve_forever-err %s: %s ⇒ 重启' % (type(e).__name__,
                                                      str(e)[:160]))
            try:
                srv.server_close()
            except BaseException:
                pass
            try:
                time.sleep(0.5)
                srv = RobustServer(('127.0.0.1', port), handler)
                _log('已重建监听 %d' % port)
            except BaseException as e2:
                _log('重建失败 %s ⇒ 5s 后重试' % str(e2)[:120])
                time.sleep(5)
                try:
                    srv = RobustServer(('127.0.0.1', port), handler)
                except BaseException as e3:
                    _log('重建仍失败 %s ⇒ 退出' % str(e3)[:120])
                    break
    try:
        srv.server_close()
    except BaseException:
        pass


if __name__ == '__main__':
    main()
