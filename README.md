# 手勢遊戲機

對著鏡頭用手玩的網頁遊戲合集，用 MediaPipe Hand Landmarker 在瀏覽器裡即時偵測手部。

**線上玩：** https://a0303031-dot.github.io/hand-ninja/

## 遊戲

| 遊戲 | 路徑 | 玩法 |
|---|---|---|
| 手刀切水果 | [`fruit/`](fruit/) | 揮動食指當刀切水果，別切到炸彈。單人或雙人 PK（兩邊球路相同，限時 60 秒比分數） |
| 雙手拉弓 | [`hand-bow/`](hand-bow/) | 一手撐弓、一手捏住拉弦，放開射箭，限時射中飄浮標靶 |
| 拉弓雙人對戰 | [`hand-bow/duel.html`](hand-bow/duel.html) | 兩人各守一座塔，隔著城牆互射，先打爆對方的塔就贏 |
| 手槍殭屍 | [`hand-zombie/`](hand-zombie/) | 比手槍、翹拇指上膛、壓拇指開槍，張開手掌換彈。單人或雙人合作 |
| 手指搶答王 | [`hand-quiz/`](hand-quiz/) | 雙人比 1～4 根手指搶答選擇題。題庫：共同知識、算數（每局隨機出題）、電子工程、金曲猜歌、混合，或用自己的音樂檔猜歌 |
| 手勢格鬥 | [`hand-fight/`](hand-fight/) | 往前推手出直拳、比 ✌ 出手刀、雙拳舉在臉前格擋，雙掌合起再推出放氣功波。單人對電腦或雙人 PK，三戰兩勝 |
| 節拍方塊 | [`hand-rhythm/`](hand-rhythm/) | 方塊跟著節拍衝向判定線，食指移進那條軌道的判定框就是點擊。三首即時合成的原創曲，也能載入自己的音樂自動產生譜面。單人或雙人 PK |
| 空中畫圖 | [`hand-draw/`](hand-draw/) | 伸出食指在空中畫，張手掌擦掉、捏合換色。自由畫可存 PNG；臨摹挑戰描圖形、注音、國字拿 0～100 分；你畫我猜有 100 多題，大家用嘴巴猜。（單人 / 雙人 PK） |
| 霓虹拼塊 | [`hand-cube/`](hand-cube/) | 捏住彩色積木在 3D 空間裡移動，另一手撥動旋轉，剛好塞滿半透明的目標形狀就過關。18 關從 2 塊到 6 塊，雙人分割畫面比快。（單人 / 雙人 PK） |
| 手勢賽車 | [`hand-race/`](hand-race/) | 雙手握拳像握方向盤一樣轉彎，張開手掌煞車，往鏡頭推一下放氮氣，也可以單手傾斜控制。三條 3D 賽道，單人競賽（電腦對手三種難度）、計時挑戰（和自己最佳紀錄的幽靈車比）、雙人分割畫面 PK |

另有 [`hand-gesture.html`](hand-gesture.html) 手勢追蹤實驗室，可以看即時偵測到的手部骨架。

## 注意

- 雙人遊戲：兩人並排站，畫面左邊是 P1、右邊是 P2。
- 沒有鏡頭時可以改用滑鼠、鍵盤或觸控玩。
- 手機要用上面的 https 網址開啟才能使用鏡頭，直接打開下載的 HTML 檔，瀏覽器不會給鏡頭權限。
- 影像只在本機瀏覽器處理，不會上傳。手勢模型與函式庫從 jsDelivr 與 Google 的公開 CDN 載入，第一次開啟約需 10 到 30 秒。

## 直接下載（不需網路）

打包好的檔案放在 [Releases](https://github.com/a0303031-dot/hand-ninja/releases/latest)：

- [單檔版 hand-ninja-single.html](https://github.com/a0303031-dot/hand-ninja/releases/latest/download/hand-ninja-single.html)（14.6 MB）：電腦用 Chrome 或 Edge 雙擊就能玩。
- [離線資料夾版 hand-ninja-offline.zip](https://github.com/a0303031-dot/hand-ninja/releases/latest/download/hand-ninja-offline.zip)（10.7 MB）：解壓縮後雙擊 `start_offline.pyw`，需要 Python 3。

兩種版本的差別與自己打包的方法見下面兩節。

## 離線版（電腦，不需網路）

```
python tools/build_offline.py
```

會產生 `offline/` 資料夾（約 25 MB，不進 git）：所有遊戲的 CDN 網址改指向資料夾內的 `vendor/`，MediaPipe、WASM、手部模型與 three.js 只放一份，全部遊戲共用。缺少的 vendor 檔會用 `npm pack`（驗 sha512）與 curl 自動下載到 `tools/vendor/`。

開啟方式：雙擊 `offline/start_offline.pyw`（不會出現命令視窗），會在本機開伺服器（只綁 127.0.0.1）並打開 `http://localhost:5510/`，遊戲分頁都關掉約 3 分鐘後自動停止。需要 Python 3。整個 `offline/` 資料夾可以複製到其他電腦使用。直接雙擊 HTML 檔無法載入 vendor，要用啟動檔開。

## 單檔版（一個 HTML 檔，雙擊就能玩）

```
python tools/build_single.py
```

會產生 `single/手勢遊戲機.html`（約 14 MB，不進 git）。所有遊戲、MediaPipe、WASM、手部模型與 three.js 都包在這一個檔案裡，不需要網路、Python 或伺服器，用 Chrome 或 Edge 雙擊就能玩，也可以直接傳給別人。遊戲之間用網址的 `#` 切換（例如 `#fruit`、`#hand-bow/duel`）。手機打開下載的 HTML 檔時瀏覽器不給鏡頭權限，手機請用上面的線上網址。
