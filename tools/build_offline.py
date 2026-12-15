"""把整個手勢遊戲機打包成離線版資料夾 offline/。

做法：複製網站所有頁面，把 CDN 網址改指向 offline/vendor/ 裡的本機檔案。
MediaPipe 函式庫、WASM、手部模型、three.js 只放一份，所有遊戲共用。
離線版要用 localhost 網址開啟（雙擊 offline/start_offline.cmd），
直接雙擊 HTML 檔時絕對路徑 /vendor/ 會失效。

vendor 檔案放在 tools/vendor/（不進 git），缺檔時會自動下載：
  mediapipe/  npm pack @mediapipe/tasks-vision@1.2.3（npm 驗 sha512）
  three/      npm pack three@0.187.0（npm 驗 sha512）
  models/     storage.googleapis.com 的 hand_landmarker float16/1

用法：python tools/build_offline.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
VENDOR = os.path.join(TOOLS, "vendor")
OUT = os.path.join(ROOT, "offline")
MARKER = ".offline-build"           # 只清除帶這個標記的輸出資料夾，避免誤刪

MP_VER = "1.2.3"
THREE_VER = "0.187.0"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"

VENDOR_FILES = [
    "mediapipe/vision_bundle.mjs",
    "mediapipe/wasm/vision_wasm_internal.js",
    "mediapipe/wasm/vision_wasm_internal.wasm",
    "models/hand_landmarker.task",
    "three/three.module.js",
    "three/three.core.js",
]

# 原始網址 -> 本機路徑（網站根目錄 = offline/）
REWRITES = [
    ("https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP_VER}/vision_bundle.mjs", "/vendor/mediapipe/vision_bundle.mjs"),
    ("https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP_VER}/wasm", "/vendor/mediapipe/wasm"),
    ("https://cdn.jsdelivr.net/npm/three@${THREE_VER}/build/three.module.js", "/vendor/three/three.module.js"),
    (MODEL_URL, "/vendor/models/hand_landmarker.task"),
    # 錯誤訊息裡提到 CDN 的句子，改成離線版的說法
    ("請確認網路連線，或公司防火牆未封鎖 cdn.jsdelivr.net。", "離線資料夾裡的函式庫不完整，請重新執行 tools/build_offline.py。"),
    ("無法從 storage.googleapis.com 取得模型檔，請檢查網路。", "離線資料夾裡找不到模型檔，請重新執行 tools/build_offline.py。"),
    ("請確認網路連線，或防火牆沒有封鎖 cdn.jsdelivr.net。", "離線資料夾裡的函式庫不完整，請重新執行 tools/build_offline.py。"),
    ("無法從 storage.googleapis.com 下載模型，請檢查網路。", "離線資料夾裡找不到模型檔，請重新執行 tools/build_offline.py。"),
    ("請確認網路連線，或防火牆沒有封鎖 cdn.jsdelivr.net，再重新整理頁面。", "離線資料夾裡的函式庫不完整，請重新執行 tools/build_offline.py。"),
]
# 心跳：啟動器沒有視窗可關，頁面每 20 秒通知伺服器還開著，全部分頁關掉後伺服器自己停
HEARTBEAT = ('<script>/* offline-heartbeat */(()=>{const p=()=>fetch("/__ping",{cache:"no-store"}).catch(()=>{});'
             'p();setInterval(p,20000);})();</script>\n</body>')
FORBIDDEN = re.compile(r"cdn\.jsdelivr\.net|storage\.googleapis\.com|unpkg\.com|fonts\.googleapis\.com|cdnjs\.cloudflare\.com")
SKIP_DIRS = {"tools", "offline", "single", ".git"}   # 打包輸出資料夾不能被當成頁面


def npm_pack(spec, members, dest):
    """npm pack 會用 registry 的 sha512 驗證 tarball，再用 Windows 內建 tar 解出需要的檔。"""
    with tempfile.TemporaryDirectory() as tmp:
        npm = shutil.which("npm") or "npm"
        out = subprocess.run([npm, "pack", spec, "--silent"], cwd=tmp, capture_output=True, text=True, shell=os.name == "nt")
        if out.returncode:
            sys.exit(f"npm pack {spec} 失敗：{out.stderr.strip()}")
        tgz = os.path.join(tmp, out.stdout.strip().splitlines()[-1])
        tar = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")
        subprocess.run([tar, "-xzf", tgz, "-C", tmp] + ["package/" + m for m, _ in members], check=True)
        for m, target in members:
            os.makedirs(os.path.dirname(os.path.join(dest, target)), exist_ok=True)
            shutil.copy2(os.path.join(tmp, "package", m), os.path.join(dest, target))


def ensure_vendor():
    missing = [f for f in VENDOR_FILES if not os.path.isfile(os.path.join(VENDOR, f))]
    if not missing:
        return
    print("vendor 缺檔，開始下載：", ", ".join(missing))
    if any(f.startswith("mediapipe/") for f in missing):
        npm_pack(f"@mediapipe/tasks-vision@{MP_VER}", [
            ("vision_bundle.mjs", "mediapipe/vision_bundle.mjs"),
            ("wasm/vision_wasm_internal.js", "mediapipe/wasm/vision_wasm_internal.js"),
            ("wasm/vision_wasm_internal.wasm", "mediapipe/wasm/vision_wasm_internal.wasm"),
        ], VENDOR)
    if any(f.startswith("three/") for f in missing):
        npm_pack(f"three@{THREE_VER}", [
            ("build/three.module.js", "three/three.module.js"),
            ("build/three.core.js", "three/three.core.js"),
            ("LICENSE", "three/LICENSE"),
        ], VENDOR)
    if "models/hand_landmarker.task" in missing:
        os.makedirs(os.path.join(VENDOR, "models"), exist_ok=True)
        # 用 curl：公司網路的 TLS 攔截會讓 Python 的憑證檢查失敗，curl 走 Windows 憑證存放區
        subprocess.run(["curl", "-sSfL", "--ssl-no-revoke", "-o", os.path.join(VENDOR, "models", "hand_landmarker.task"), MODEL_URL], check=True)
    still = [f for f in VENDOR_FILES if not os.path.isfile(os.path.join(VENDOR, f))]
    if still:
        sys.exit("下載後仍缺檔：" + ", ".join(still))


def find_pages():
    pages = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        pages += [os.path.relpath(os.path.join(d, f), ROOT) for f in files if f.endswith(".html")]
    return sorted(pages)


def main():
    ensure_vendor()

    if os.path.isdir(OUT):
        if not os.path.isfile(os.path.join(OUT, MARKER)):
            sys.exit(f"{OUT} 不是打包產生的資料夾（沒有 {MARKER}），不敢清除，請手動確認。")
        try:
            shutil.rmtree(OUT)
        except PermissionError:
            sys.exit("offline 資料夾正被使用中（檔案總管、命令視窗停在裡面，或離線伺服器還在跑），關掉後再打包一次。")
    os.makedirs(OUT)
    open(os.path.join(OUT, MARKER), "w").close()

    problems = []
    for rel in find_pages():
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            html = f.read()
        for m in re.finditer(r'const (MP_VER|THREE_VER)\s*=\s*"([^"]+)"', html):
            want = MP_VER if m.group(1) == "MP_VER" else THREE_VER
            if m.group(2) != want:
                problems.append(f"{rel}：{m.group(1)} 是 {m.group(2)}，vendor 是 {want}，請同步版本")
        n = 0
        for old, new in REWRITES:
            n += html.count(old)
            html = html.replace(old, new)
        if rel == "index.html":
            html = html.replace("<title>手勢遊戲機</title>", "<title>手勢遊戲機（離線版）</title>", 1)
        if html.count("</body>") != 1:
            problems.append(f"{rel}：找不到唯一的 </body>，無法加入心跳")
        html = html.replace("</body>", HEARTBEAT, 1)
        for i, line in enumerate(html.splitlines(), 1):
            if FORBIDDEN.search(line):
                problems.append(f"{rel}:{i} 還有外部網址：{line.strip()[:120]}")
        dst = os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
        print(f"{rel:24s} 改寫 {n} 處")

    if problems:
        print("\n".join(problems))
        sys.exit("打包中止：上面這些地方還會連外網或版本不符。")

    for f in VENDOR_FILES + ["three/LICENSE"]:
        src = os.path.join(VENDOR, f)
        if os.path.isfile(src):
            os.makedirs(os.path.dirname(os.path.join(OUT, "vendor", f)), exist_ok=True)
            shutil.copy2(src, os.path.join(OUT, "vendor", f))
    for f in ("start_offline.cmd", "start_offline.pyw", "arcade.ico"):
        shutil.copy2(os.path.join(TOOLS, f), os.path.join(OUT, f))

    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
    print(f"輸出 {OUT}  共 {size / 1e6:.1f} MB")
    print("開啟方式：雙擊 offline\\start_offline.pyw（不會出現命令視窗）")


if __name__ == "__main__":
    main()
