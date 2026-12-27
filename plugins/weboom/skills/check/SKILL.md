---
name: check
description: 對 weboom 專案的整個產品做全面檢查：完整測試、獨立審查、資安檢查、規格書完整度。只回報、不修改程式。使用者要求獨立審查、完整測試、資安檢查或整體健檢時使用。
argument-hint: "[範圍或重點，例如 資安]（預設：全部）"
---

# 全面檢查

範圍：$ARGUMENTS

先完整讀過 `${CLAUDE_PLUGIN_ROOT}/references/rules.md` 與 `.blueprint/index`。`.weboom/current.md` 的 status 不是 `done` 時，依 `rules.md` 的「這一輪還沒結束」處理。

只回報問題，不修改程式碼。使用者指定範圍時，只做相關項目。

## 項目

1. **完整測試**：執行全部自動測試與建置，再照 `verification/` 逐一實際操作所有功能，特別是跨功能的流程。專案採用 Bombadil 時，用全部不變規則執行 5 分鐘以上；採用 Impeccable 時，掃描所有主要頁面。做法見 `${CLAUDE_PLUGIN_ROOT}/references/tools.md`。
2. **獨立審查**：啟動 `weboom:reviewer` 代理審查整個產品，不是某一輪的差異。
3. **資安**：啟動另一個 `weboom:reviewer` 代理，指定只做資安。已安裝 `security-audit` skill 時，依 `${CLAUDE_PLUGIN_ROOT}/references/tools.md` 估算完整審查的代價，由使用者決定要不要加做。
4. **規格書完整度**：啟動 `weboom:reviewer` 代理，只准讀 `.blueprint/`，列出「重建這個專案時還得猜什麼」。再對照程式碼，找出規格書與現況不符之處。

2、3、4 互相獨立，可同時啟動。

## 整理結果

1. 親自查證每個問題：能重現，或能指出確切的程式碼。查證不了的標明「未確認」，不要當成事實。
2. 合併重複項目，依嚴重程度寫入待辦，移除已不存在的舊項目。
3. 規格書缺漏直接補上，因為那是記錄現況，不是修改產品。規格與程式不一致且涉及使用者的決策時，列為待辦，由使用者決定以哪個為準。
4. 提交規格書與待辦。
5. 告訴使用者最重要的問題、通過的項目，以及沒檢查到的範圍，然後到檢查點。要修哪些由使用者決定，每項修正都走 `weboom:work`。
