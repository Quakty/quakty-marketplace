# quakty-ruleset

強制使用者層級與專案層級的 CLAUDE.md 每條規範都標明原因與時效，並定期審查。需要 `python3` 與 `git` 2.31 以上。

## 標籤

```markdown
- 資料表變更一律寫 migration #why: 正式環境曾因手動改表而不一致 #forever
- API 呼叫保留 v1 格式 #why: 舊版 App 仍在使用 #until: 舊版 App 下架
- 測試只跑單執行緒 #why: 測試資料庫會互相干擾 #review: 2027-06-30
```

| 標籤 | 意義 | 要求 |
| --- | --- | --- |
| `#why:` | 規範存在的原因 | 必填，一個 |
| `#review:` | 需重新檢視的日期 | 三選一，`YYYY-MM-DD` |
| `#until:` | 失效的日期或原因 | 三選一 |
| `#forever` | 永久規範 | 三選一 |

頂層清單項目（連同其子項目）與一般段落各算一條規範。標題、引用（`>`）、程式碼區塊、HTML 註解、`@import` 不算；背景說明請寫在引用裡。開頭註解含有「Do not edit」的工具產生檔會略過。

## 層級

- 專案內最多 5 層：根目錄為第 1 層，往下每個有 CLAUDE.md 的目錄加一層。使用者層級不計。
- 根目錄以外，每層至少 3 條規範，否則須併入上層。
- `CLAUDE.md`、`.claude/CLAUDE.md`、`CLAUDE.local.md` 在同一目錄視為同一層。

## 何時檢查

| 時機 | 行為 |
| --- | --- |
| Claude 寫入 CLAUDE.md 後 | 不合格就要求 Claude 立即修正 |
| Claude 結束回合前 | 本次工作階段動過的 CLAUDE.md 不合格就擋下一次（含經由 Bash 修改） |
| 工作階段開始 | 有違規、有規範到期、或超過 30 天未審查時提醒 |
| 手動 `/quakty-ruleset:review` | 完整審查：移除、重複、互斥、層級；同意後才修改 |

手動編輯不會經過 hook，可用腳本接 pre-commit 或 CI，有違規時 exit 1：

```
python3 plugins/quakty-ruleset/scripts/ruleset.py check .
```

## Worktree

以 `git-common-dir` 辨識同一個 repo。不同 worktree 的相同規範不算重複，相同問題只報一次，審查日期共用；同一 worktree 內的重複仍會抓出。巢狀在專案內的 worktree 不會被當成子目錄。

## 測試

```
python3 scripts/test_ruleset.py
```
