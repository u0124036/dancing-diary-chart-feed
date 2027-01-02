# dancing-diary-chart-feed

DancingDiary App 的熱門舞曲資料。GitHub Actions 每天台北時間 06:00 執行 `build_feed.py`，抓 Apple Music 公開榜單與 YouTube 舞蹈影片量，輸出 `feed.json`。

- App 讀取：`https://raw.githubusercontent.com/u0124036/dancing-diary-chart-feed/main/feed.json`
- 最終排名在 App 端；排程端決定舞蹈訊號名次：韓文／日文舞曲 ×1.20（上限）、季節歌 ×0.80，並依 App 同規則預演，完整榜單取前 20 名、同演出者最多 3 首、季節歌最多 1 首。有效來源每多一個加 1.5%，最高 4.5%，觀看數不計分（dance-chart-daily#11）。feed 保留候選與訊號供 App 排序，只在超額時移除進入前 20 的季節歌。演唱會 dance break 與舞台直拍計入同一首歌熱度。
- YouTube 金鑰放在 repo 的 Actions secret `YOUTUBE_API_KEY`，不在程式碼裡。沒有金鑰時只輸出串流名次。
- 每次 Actions 執行都會將 `feed.json` 與每首歌的原始搜尋快取 `youtube-raw-results.json`（不含金鑰）上傳為 artifact，可用 `gh run download <run_id>` 下載後執行 `python3 build_feed.py --replay youtube-raw-results.json` 離線調參，不消耗 YouTube 每日配額。
- `reels_candidates.json` 是人工更新的 Instagram 舞蹈 Reels 歌單，只用來補候選歌，不影響名次計分。每首填 `title`、`artist` 與 `reels`（公開 Reels 連結，格式 `https://www.instagram.com/reel/<代碼>/`）；只填確認過歌名的歌。發布時間由連結換算，最近 7 天計 1、第 8–14 天計 0.5、超過 14 天自動失效；每天最多取 10 首優先查 YouTube，仍要有至少 5 支近 14 天舞蹈影片才會進 feed。查詢總數不變，所以會擠掉排在最後的候選歌。
