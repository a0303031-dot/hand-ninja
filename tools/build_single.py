"""把整個手勢遊戲機打包成「單一 HTML 檔」，雙擊就能玩，不需要網路、Python 或伺服器。

做法：
- 所有頁面的 HTML 以 JSON 放進同一個檔案，用網址的 #片段 切換（#fruit、#hand-bow/duel…）。
- MediaPipe 函式庫、WASM、手部模型、three.js 用 gzip + base64 內嵌一份，
  開啟時在瀏覽器裡解壓成 blob 網址，再把頁面裡的 CDN 網址換成 blob 網址後寫入畫面。
- 只有遊戲頁才解壓函式庫，首頁開得很快；three.js 只有用到 3D 的頁面會解壓。

限制：電腦的 Chrome／Edge 雙擊開啟可用鏡頭；手機打開下載的 HTML 檔，瀏覽器不給鏡頭權限。

vendor 檔案與離線資料夾版共用 tools/vendor/，缺檔時自動下載（見 build_offline.py）。

用法：python tools/build_single.py [輸出路徑]
預設輸出 single/手勢遊戲機.html（不進 git）。
"""
import base64
import gzip
import json
import os
import posixpath
import re
import sys

import build_offline as bo   # 共用版本號、vendor 下載、頁面列表、外部網址檢查

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(bo.ROOT, "single", "手勢遊戲機.html")

MP_TPL = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP_VER}"
REWRITES = [
    (MP_TPL + "/vision_bundle.mjs", "__OFF_MP__"),
    (MP_TPL + "/wasm", "__OFF_WASM__"),
    ("https://cdn.jsdelivr.net/npm/three@${THREE_VER}/build/three.module.js", "__OFF_THREE__"),
    (bo.MODEL_URL, "__OFF_MODEL__"),
    ("請確認網路連線，或公司防火牆未封鎖 cdn.jsdelivr.net。", "單檔版內嵌的函式庫無法解開，請改用最新版 Chrome 或 Edge。"),
    ("無法從 storage.googleapis.com 取得模型檔，請檢查網路。", "單檔版內嵌的模型無法解開，請改用最新版 Chrome 或 Edge。"),
    ("請確認網路連線，或防火牆沒有封鎖 cdn.jsdelivr.net。", "單檔版內嵌的函式庫無法解開，請改用最新版 Chrome 或 Edge。"),
    ("無法從 storage.googleapis.com 下載模型，請檢查網路。", "單檔版內嵌的模型無法解開，請改用最新版 Chrome 或 Edge。"),
    ("請確認網路連線，或防火牆沒有封鎖 cdn.jsdelivr.net，再重新整理頁面。", "單檔版內嵌的函式庫無法解開，請改用最新版 Chrome 或 Edge。"),
]
# 每頁都加：網址的 #片段 改變（點連結、按上一頁）就重新載入，由載入器換成對應頁面
HASH_RELOAD = '<script>addEventListener("hashchange",()=>location.reload());</script>\n</body>'

VENDOR_EMBED = {   # 載入器用的 id: tools/vendor 底下的路徑
    "mp": "mediapipe/vision_bundle.mjs",
    "wasmjs": "mediapipe/wasm/vision_wasm_internal.js",
    "wasm": "mediapipe/wasm/vision_wasm_internal.wasm",
    "model": "models/hand_landmarker.task",
    "three": "three/three.module.js",
    "threecore": "three/three.core.js",
}

LOADER = r"""
(async () => {
  const boot = document.getElementById("boot");
  // document.open() 會清掉整個 DOM，所以先把內嵌資料讀進變數
  const PAGES = JSON.parse(document.getElementById("pages").textContent);
  const V = {};
  for (const el of document.querySelectorAll("script[data-v]")) V[el.dataset.v] = el.textContent;
  const key = decodeURIComponent(location.hash.slice(1)) || "home";
  let html = PAGES[key] || PAGES.home;

  const unzip = async (id, type) => {
    const bin = Uint8Array.from(atob(V[id]), (c) => c.charCodeAt(0));
    const raw = await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"))).blob();
    return new Blob([raw], { type });
  };
  const url = (b) => URL.createObjectURL(b);
  const js = "text/javascript";
  const sub = {};

  if (html.includes("__OFF_MP__")) {
    boot.textContent = "解開手勢函式庫與模型…";
    const [bundle, wasmJs, wasmBin, model] = await Promise.all([
      unzip("mp", js), unzip("wasmjs", js), unzip("wasm", "application/wasm"), unzip("model", "application/octet-stream"),
    ]);
    const b = url(bundle), loader = url(wasmJs), bin = url(wasmBin);
    // 包一層模組：其他匯出照舊，FilesetResolver 改成直接回傳內嵌 WASM 的 blob 網址
    const wrapper = `export * from "${b}";
export const FilesetResolver = { forVisionTasks: async () => ({ wasmLoaderPath: "${loader}", wasmBinaryPath: "${bin}" }) };`;
    sub.__OFF_MP__ = url(new Blob([wrapper], { type: js }));
    sub.__OFF_WASM__ = "embedded";
    sub.__OFF_MODEL__ = url(model);
  }
  if (html.includes("__OFF_THREE__")) {
    const core = url(await unzip("threecore", js));
    const mod = (await (await unzip("three", js)).text()).replaceAll("__OFF_THREE_CORE__", core);
    sub.__OFF_THREE__ = url(new Blob([mod], { type: js }));
  }
  for (const [k, v] of Object.entries(sub)) html = html.replaceAll(k, v);
  document.open(); document.write(html); document.close();
})().catch((e) => {
  document.getElementById("boot").textContent = "載入失敗：" + (e && e.message || e) + "。請用最新版 Chrome 或 Edge 開啟。";
});
"""


def page_key(rel):
    """fruit/index.html -> fruit；hand-bow/duel.html -> hand-bow/duel；index.html -> home"""
    k = rel.replace("\\", "/")
    k = k[:-len(".html")]
    if k.endswith("/index"):
        k = k[:-len("/index")]
    return "home" if k == "index" else k


def rewrite_links(rel, html, keys, problems):
    base = posixpath.dirname(rel.replace("\\", "/"))

    def target(href):
        p = posixpath.normpath(posixpath.join(base, href))
        if href.endswith("/") or p == ".":
            p = posixpath.join(p, "index.html")
        p = posixpath.normpath(p)
        k = page_key(p)
        if k not in keys:
            problems.append(f"{rel}：連結 {href} 指到不存在的頁面")
        return "#" + k

    html = re.sub(r'href="([^"#:]+)"', lambda m: f'href="{target(m.group(1))}"', html)
    html = re.sub(r"location\.href\s*=\s*'([^'#:]+)'", lambda m: f"location.href='{target(m.group(1))}'", html)
    return html


def b64gz(path, patch=None):
    with open(path, "rb") as f:
        data = f.read()
    if patch:
        data = patch(data)
    return base64.b64encode(gzip.compress(data, 9, mtime=0)).decode("ascii")


def main():
    bo.ensure_vendor()
    rels = bo.find_pages()
    keys = {page_key(r) for r in rels}
    pages, problems = {}, []
    for rel in rels:
        with open(os.path.join(bo.ROOT, rel), encoding="utf-8") as f:
            html = f.read()
        for m in re.finditer(r'const (MP_VER|THREE_VER)\s*=\s*"([^"]+)"', html):
            want = bo.MP_VER if m.group(1) == "MP_VER" else bo.THREE_VER
            if m.group(2) != want:
                problems.append(f"{rel}：{m.group(1)} 是 {m.group(2)}，vendor 是 {want}，請同步版本")
        if "location.hash" in html or "hashchange" in html:
            problems.append(f"{rel}：頁面自己用到 location.hash，會跟單檔版的切頁方式衝突")
        n = 0
        for old, new in REWRITES:
            n += html.count(old)
            html = html.replace(old, new)
        html = rewrite_links(rel, html, keys, problems)
        if rel == "index.html":
            html = html.replace("<title>手勢遊戲機</title>", "<title>手勢遊戲機（單檔版）</title>", 1)
        if html.count("</body>") != 1:
            problems.append(f"{rel}：找不到唯一的 </body>")
        html = html.replace("</body>", HASH_RELOAD, 1)
        for i, line in enumerate(html.splitlines(), 1):
            if bo.FORBIDDEN.search(line):
                problems.append(f"{rel}:{i} 還有外部網址：{line.strip()[:120]}")
        pages[page_key(rel)] = html
        print(f"{rel:24s} -> #{page_key(rel):16s} 改寫 {n} 處")

    if problems:
        print("\n".join(problems))
        sys.exit("打包中止：上面這些地方還會連外網、版本不符或連結有問題。")

    three_patch = lambda d: d.replace(b"'./three.core.js'", b"'__OFF_THREE_CORE__'")
    blobs = []
    for vid, path in VENDOR_EMBED.items():
        data = b64gz(os.path.join(bo.VENDOR, path), three_patch if vid == "three" else None)
        blobs.append(f'<script type="text/plain" data-v="{vid}">{data}</script>')
    with open(os.path.join(bo.VENDOR, "three", "three.module.js"), "rb") as f:
        if f.read().count(b"'./three.core.js'") == 0:
            sys.exit("three.module.js 裡找不到 './three.core.js'，three 版本可能變了，請檢查打包方式。")

    pages_json = json.dumps(pages, ensure_ascii=False).replace("<", "\\u003c")
    doc = ("<!doctype html>\n<html lang=\"zh-Hant\"><head><meta charset=\"utf-8\">"
           "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
           "<title>手勢遊戲機（單檔版）</title></head>\n"
           "<body style=\"margin:0;background:#0b0f1a;color:#8a97b6;font:15px system-ui,sans-serif\">\n"
           "<p id=\"boot\" style=\"padding:24px\">載入中…（需要 Chrome 或 Edge）</p>\n"
           f"<script type=\"application/json\" id=\"pages\">{pages_json}</script>\n"
           + "\n".join(blobs) +
           f"\n<script>{LOADER}</script>\n</body></html>\n")

    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)
    print(f"輸出 {OUT}  共 {os.path.getsize(OUT) / 1e6:.1f} MB")
    print("開啟方式：用 Chrome 或 Edge 直接雙擊這個 HTML 檔")


if __name__ == "__main__":
    main()
