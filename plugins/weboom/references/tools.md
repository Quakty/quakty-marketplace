# 選用的外部工具

以下三個第三方工具補強 weboom 的檢查，全部選用。weboom 自己的考題、驗證與審查一律照做，不因為用了外部工具而省略；沒有安裝、平台不支援或執行失敗時照常繼續，並在交付時說明少了哪項檢查。

## 共同規則

- **第一次用得上時問一次**：說明用途、代價與安裝方式，由使用者決定。決定與確切版本寫入 `.blueprint/stack`，之後照紀錄執行，不再問。
- **`.blueprint/` 是唯一的規格**：外部工具的建議與規格衝突時以規格為準。不執行會另外建立規格檔的指令。
- **結果先查證**：工具回報的是線索。能重現或能指出程式碼才算問題，再依 weboom 的分類處理。
- 報告與執行紀錄放在專案外的暫存目錄，不提交；其中可能有未修補的弱點。
- 只用於本機或預覽版，不用於正式網址。

| 工具 | 補強什麼 | 在哪裡用 |
| --- | --- | --- |
| [Bombadil](https://github.com/antithesishq/bombadil) | 自動亂點亂填，找出沒想到的操作順序造成的錯誤 | 出考題、驗證、全面檢查 |
| [Impeccable](https://github.com/pbakaus/impeccable) | 用固定規則找出畫面缺陷與常見的 AI 樣板感 | 驗證、全面檢查 |
| [security-audit](https://github.com/cloudflare/security-audit-skill) | 更深入的資安審查 | 審查、全面檢查 |

## Bombadil：不變規則

適合有狀態、操作順序很多的功能，例如編輯、購物車、多步驟表單。純內容頁不需要。

需要 Chrome 或 Chromium；支援 Linux 與 Apple Silicon Mac，Windows 請用 WSL。安裝為開發相依套件：`npm install --save-dev @antithesishq/bombadil`。

**出題**（由出題代理做）：先執行 `npx bombadil skill show writing-specifications` 了解寫法，再把規格中「任何時候都成立」的行為寫成不變規則，例如「總額永遠等於各項小計的總和」。每條對應一條規格，並列入 `verification/` 的考題檔。不變規則不能取代一般考題：功能還沒做時它可能直接通過。

**執行**：

```
npx bombadil browser test --headless --exit-on-violation --time-limit 1m --output-path <暫存檔> <本機網址> <規格檔>
```

- 結束碼 0 是時間內沒找到問題，不代表沒有問題；2 是違反規則；1 是沒有正常執行，不能當成通過。
- 它會真的送出表單與刪除資料。只用可丟棄的資料，並先確認寄信、付款等外部服務都已換成測試用的替身。
- 找到問題時保留紀錄檔，用輸出中的 `--reproduce` 指令重現。確認是產品錯誤後，由出題代理補一題固定步驟的考題，再修正，因為隨機測試下次不一定會再碰到。

## Impeccable：畫面掃描

```
npx impeccable@<版本> detect --json --viewport 375x812 <本機網址>
```

對這一輪改到的頁面，在 375、768、1280 px 寬度各掃一次。需要 Chrome、Chromium 或 Edge；第一次執行會下載掃描程式。結束碼 0 是沒有發現，2 是有發現，1 是沒有掃成功。

- `category` 為 `quality`（對比不足、溢出等）：查證後修正。
- `category` 為 `slop`（字體太常見、紫色漸層等）：這是品味判斷。`.blueprint/style` 明訂的就忽略；沒有明訂的才考慮調整，並補進規格。

以上不需要安裝它的 plugin。使用者另外裝了 plugin 時：

- 全面檢查可請審查代理用 `impeccable` skill 的 `critique` 或 `audit` 檢查主要頁面，採用它的唯讀代理執行方式，不寫入專案。
- 不執行 `init` 與 `document`：它們會建立 `PRODUCT.md`、`DESIGN.md`，與 `.blueprint/` 重複。
- 安裝前告訴使用者：它的 hook 會在每個專案編輯畫面檔案時自動檢查，不限 weboom 專案。

## security-audit：深入資安審查

需要 Node.js 18 以上，依它的 README 把 skill 複製到 `~/.claude/skills/security-audit`。

- **審查一輪工作**：這一輪動到登入或權限、使用者輸入、資料庫查詢、檔案路徑、外部請求、加密或金鑰時，審查代理用它的 diff review 模式審查工作分支與主線的差異。只用一個代理，不執行程式。
- **全面檢查**：完整審查會啟動許多代理，依專案大小可能花數十分鐘到數小時、數十美元。每次都先用它的 `advise.cjs` 估算，把代理數與時間告訴使用者，同意後才執行。由主對話執行，因為審查代理不能再啟動代理。使用者不同意就只做 weboom 自己的資安審查。

結果一律依「資安不擋功能」處理：查證後寫入待辦。
