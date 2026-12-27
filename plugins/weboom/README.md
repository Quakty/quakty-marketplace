# weboom

> Fast & automated web building, with you in the driver's seat.

你決定做什麼、是否上線；weboom 負責釐清、出考題、實作、驗證、審查與發布，並讓 `.blueprint/` 規格書反映專案現況。需要 `git`；建議另備瀏覽器工具，讓 weboom 能實際操作畫面。

## 流程

```mermaid
flowchart TD
  A[定方向] --> B[建規格書] --> C[初始化專案] --> D{檢查點<br>使用者決定}
  D -->|選一項工作| E[工作迴圈]
  E -->|做完| D
  D <-->|想檢查整體| F[全面檢查]
  D -->|要發布| G[發布迴圈]
  G -->|發布結束| D
```

工作迴圈的步驟，以及選用的外部工具在哪一步加入（虛線，沒裝就略過）：

```mermaid
flowchart TD
  S1[釐清] --> S2[切小] --> S3[出考題] --> S4[實作] --> S5{驗證}
  S5 -->|通過| S6{審查}
  S5 -->|沒過| S4
  S6 -->|通過| S7[交付]
  S6 -->|沒過| S4
  B1([Bombadil<br>把規格寫成不變規則]) -.-> S3
  B2([Bombadil<br>隨機操作，找違反規則處]) -.-> S5
  I1([Impeccable<br>提出風格與版面，由你選]) -.-> S1
  I2([Impeccable<br>製作與潤飾畫面]) -.-> S4
  I3([Impeccable<br>掃描改到的頁面]) -.-> S5
  A([security-audit<br>每輪改到程式就加做]) -.-> S6
```

全面檢查也可加用這三個工具；其中 security-audit 的完整審查每次都會先問你。

| 指令 | 用途 |
| --- | --- |
| `/weboom:start` | 開場，或回到檢查點 |
| `/weboom:work` | 工作迴圈：釐清 → 切小 → 出考題 → 實作 → 驗證 → 審查 → 交付 |
| `/weboom:check` | 全面檢查，只回報、不修改程式 |
| `/weboom:release` | 發布迴圈：檢查 → 預覽版 → 你同意 → 上線 → 確認，不正常就退回 |

也可以直接用說的，例如「我要留言功能」「先部署一版看看」。

## 原則

- **先出考題才實作**：由看不到實作計畫的 `examiner` 代理依規格書出題，實作者不能修改；`reviewer` 代理用 git 紀錄檢查考題是否被動過。
- **一輪結束才能插入其他動作**：中途想做別的事，要先做完，或自己用 git 處理好目前的變更。做完後想修改，就是新的一輪。
- **分支由你處理**：weboom 只在你目前所在的分支工作與提交，不建立、切換、合併或刪除分支。想隔離一輪工作，開始前先自己開好分支；擱置、丟棄與還原也用 git 處理。
- **工具用到才選**：每次附選項、取捨與推薦。
- **資安不擋功能**：問題寫入 `.blueprint/issue/to-do.md`，上線前再提醒你。
- **卡住就停**：同一個問題修 3 次仍不過，就停下來問你。

以上靠流程規則與審查維持，沒有技術上的強制阻擋。

## 選用的外部工具

沒有安裝也能完整使用；第一次用得上時 weboom 會問你一次。

| 工具 | 補強什麼 |
| --- | --- |
| [Bombadil](https://github.com/antithesishq/bombadil) | 自動操作網頁，找出沒想到的操作順序造成的錯誤 |
| [Impeccable](https://github.com/pbakaus/impeccable) | 設計畫面的風格與版面、潤飾，並掃描畫面缺陷與常見的 AI 樣板感 |
| [security-audit](https://github.com/cloudflare/security-audit-skill) | 更深入的資安審查；每輪改到程式就審查差異，完整審查較花時間與額度，每次先問你 |

審查與上線確認的部分做法參考 [ECC](https://github.com/affaan-m/ECC)。

## 目前狀態

`.weboom/current.md` 記錄這一輪做到哪一步，status 為 `working`、`waiting`（等你回答）或 `done`，中斷後可以接著做。截圖與報告在 `.weboom/tmp/`，下一輪開始時清空。整個資料夾不進 git，刪掉也不會損失成果。

## 規格書

`.blueprint/` 記錄所有決策的最新狀態，並標明由使用者或 AI 決定，目標是只看它就能重建行為與外觀相同的專案。格式可選獨立 MD、Obsidian、HTML 或其他。

採用 Impeccable 設計畫面時，專案根目錄會多出 `PRODUCT.md` 與 `DESIGN.md` 兩個 symlink，指向 `.blueprint/` 的主檔案。

`to-do.md` 會寫出尚未修補的弱點，推送到公開 repo 前請留意。
