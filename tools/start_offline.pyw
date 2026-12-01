"""手勢遊戲機離線版啟動器（無視窗）：在本機開伺服器，用 http://localhost 網址打開遊戲首頁。

雙擊這個 .pyw 檔會用 pythonw 執行，不會出現黑色的命令視窗。
只綁 127.0.0.1，只有這台電腦連得到，不會對外開放。
固定用 5510 埠，瀏覽器才會記住「允許相機」；被占用才往後找。
已經有一份在跑時，不再開第二份，直接打開網址。

沒有視窗可以關，所以靠心跳自動停止：每個頁面每 20 秒打一次 /__ping，
超過 IDLE_SEC 秒沒有任何頁面打來（遊戲分頁都關了），伺服器自己結束。
出錯時跳出訊息框；啟動與停止紀錄寫在同資料夾的 server.log。
環境變數 NINJA_NO_BROWSER=1 時不自動開瀏覽器，NINJA_IDLE_SEC 可改閒置秒數（測試用）。
"""
import functools
import http.server
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PORTS = range(5510, 5530)
TITLE_MARK = "手勢遊戲機（離線版）".encode("utf-8")
IDLE_SEC = int(os.environ.get("NINJA_IDLE_SEC", "180"))   # 背景分頁的計時器可能被瀏覽器放慢到每分鐘一次，留足餘裕
LOG = os.path.join(HERE, "server.log")

last_ping = time.monotonic()


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def alert(msg):
    """pythonw 沒有主控台，錯誤要用訊息框告訴使用者；有主控台時直接印出。"""
    log("錯誤：" + msg)
    if sys.stdout is not None:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            print(msg)
            return
        except Exception:
            pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, msg, "手勢遊戲機（離線版）", 0x30)
    except Exception:
        pass


def already_running(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=0.5) as r:
            return TITLE_MARK in r.read(4096)
    except Exception:
        return False


class Server(http.server.ThreadingHTTPServer):
    allow_reuse_address = False   # Windows 上 SO_REUSEADDR 會讓兩支程式綁同一埠不報錯，改用獨占
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm"}

    def do_GET(self):
        global last_ping
        last_ping = time.monotonic()          # 任何請求都算還有人在用
        if self.path.startswith("/__ping"):
            self.send_response(204)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, *args):
        pass


def watchdog(httpd):
    while True:
        time.sleep(5)
        if time.monotonic() - last_ping > IDLE_SEC:
            log(f"超過 {IDLE_SEC} 秒沒有頁面開著，自動停止")
            httpd.shutdown()
            return


def open_page(url):
    if os.environ.get("NINJA_NO_BROWSER") != "1":
        webbrowser.open(url)


def main():
    if not os.path.isfile(os.path.join(HERE, "index.html")):
        alert("找不到 index.html，這支程式要放在離線版資料夾裡執行。")
        return 1

    # 先直接搶埠；搶不到才檢查是不是自己的伺服器已經在跑。
    # 不能先逐一探測：Windows 連沒人聽的本機埠要等到逾時，20 個埠會白等約 10 秒
    handler = functools.partial(QuietHandler, directory=HERE)
    for port in PORTS:
        try:
            httpd = Server(("127.0.0.1", port), handler)
            break
        except OSError:
            if already_running(port):
                open_page(f"http://localhost:{port}/")
                return 0
    else:
        alert("5510 到 5529 埠都被占用，無法啟動。")
        return 1

    global last_ping
    last_ping = time.monotonic()      # 閒置計時從開始服務才起算
    url = f"http://localhost:{port}/"
    log(f"啟動 {url}")
    threading.Thread(target=watchdog, args=(httpd,), daemon=True).start()
    open_page(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()
    log("已停止")
    return 0


if __name__ == "__main__":
    sys.exit(main())
