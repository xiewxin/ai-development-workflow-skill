<p align="center"><img src="docs/images/logo.svg" width="64" height="64" alt=""></p>

<h1 align="center">AI Development Workflow</h1>

<p align="center"><strong>讓 AI 按計畫開發，讓每一次交付都有據可查。</strong></p>

<p align="center">
  <a href="https://github.com/xiewxin/ai-development-workflow-skill/releases/latest"><img src="https://img.shields.io/github/v/release/xiewxin/ai-development-workflow-skill" alt="Latest release"></a>
  <a href="https://github.com/xiewxin/ai-development-workflow-skill/actions/workflows/publication-check.yml"><img src="https://github.com/xiewxin/ai-development-workflow-skill/actions/workflows/publication-check.yml/badge.svg?branch=main" alt="Publication checks on main"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-6667aa" alt="MIT License"></a>
</p>

繁體中文 · [English](README.en.md)

為 **Codex** 與 **Claude Code** 設計的 Agent Skill。對照需求審查 Git Diff，找出範圍外的改動與遺漏的測試。也可以從需求規劃一路做到實作、驗證與複審。

[快速安裝](#安裝) · [案例](#折扣碼審查案例) · [使用模式](#四種模式) · [流程圖](#完整流程) · [架構圖](#外部工作流整合) · [更新](#進階安裝與更新)

## 安裝

準備好 Node.js 和 `npx` 後，執行下列命令。依提示選擇 AI 工具、安裝範圍（專案或全域）和安裝方式（symlink 或 copy）。

```bash
npx skills add xiewxin/ai-development-workflow-skill --skill ai-development-workflow
```

安裝後，在有未提交變更的專案開啟新對話。先試一次**唯讀審查**。

```text
使用 ai-development-workflow 審查目前的修改，包含未追蹤的新檔案。
列出可能的回歸、缺少的測試與對應程式碼位置。不要修改或提交檔案。
```

手上沒有變更？試試下方的[折扣碼範例](#折扣碼審查案例) · [其他安裝方式](#進階安裝與更新)

## 折扣碼審查案例

新增了一個測試方法，就能確認訂單金額算對了嗎？這份[範例需求](tests/fixtures/example-app/requirements/order-discount.md)要求涵蓋有效、無效、過期及未提供折扣碼四種情境。以下節錄自 [review.diff](tests/fixtures/example-app/review.diff)。

`tests/OrderServiceTest.php`

```diff
+    public function testAppliesDiscount(): void
+    {
+        // 僅驗證正常折扣碼。
+    }
```

> **審查結果示意**
>
> - `testAppliesDiscount()` 只有註解，沒有檢查折扣後的金額。原有測試也沒有確認未填折扣碼時金額維持不變。
> - Diff 中看不到無效或過期折扣碼的錯誤處理與測試，需核對實際驗證路徑。
> - Controller 直接查詢 Repository，違反範例的分層規範。應由 Service 處理折扣，並檢查 `PromotionService::validateCode()` 能否複用。

這是虛構案例，實際輸出依模型而異。[查看專案規範](tests/fixtures/example-app/AGENTS.md)

<details>
<summary>用範例重現這次審查</summary>

下載或複製本倉庫，在根目錄開啟對話，貼上下列提示詞。

```text
請使用 ai-development-workflow 唯讀審查 tests/fixtures/example-app/review.diff。
對照範例目錄中的 requirements/order-discount.md、AGENTS.md 和程式碼，
列出未滿足的驗收條件、證據與測試缺口。
```

</details>

## 能解決哪些問題？

| 開發情境 | 工作流程如何處理 |
| --- | --- |
| 只想改 A，卻動到同一檔案的 B | 逐段對照核准範圍，越界時停下並說明影響。 |
| 上次做到哪一步？ | 核對指定計畫、工作區、實際差異與測試證據，回報下一步。 |
| 測試顯示通過，仍有漏驗 | 把每個驗收條件連到對應案例和實際執行結果。 |
| 改了行為，說明文件卻沒更新 | 規劃時與驗證後都檢查模組文件，依核准範圍更新文件與索引。 |

## 四種模式

| 模式 | 適用時機 | 交付內容 |
| --- | --- | --- |
| 需求計畫 | 先釐清影響，再決定是否開工 | 方案、範圍、驗收與可執行的步驟 |
| 測試設計 | 針對已知需求設計測試 | 測試資料、邊界、斷言及回歸案例 |
| Git Diff 審查 | 提交前或審查 PR 時 | 依嚴重度排列的問題與證據 |
| 完整流程 | 從規劃到實作交付 | 經核准的計畫、實作、驗證紀錄與複審 |

可以單獨選用任一模式。獨立審查預設唯讀，明確授權修復後才處理已確認且屬於本次 Diff 的問題。

<details>
<summary>複製規劃、測試與完整流程提示詞</summary>

```text
請使用 ai-development-workflow 規劃以下需求，暫時不要實作。
請列出影響範圍及驗收條件。
```

```text
使用 ai-development-workflow 依現有設計補充測試資料、關鍵斷言與回歸案例。
只產出測試設計。
```

```text
使用 ai-development-workflow 完成以下需求。先提供計畫供我核准，
再實作、驗證並審查完整差異。需要我操作或授權時，請告訴我下一步。
不要自行提交程式碼。
```

</details>

<details>
<summary>模式細節與交接方式</summary>

- **需求計畫**：整理目標、邊界、影響、複用、風險與驗收方式；存在且相關時會讀取領域 `CONTEXT` 與 ADR，缺少時不強制建立。AI 協作成效與本機計時預設關閉，只有使用者明確要求或目標倉庫政策要求時才加入並量化。
- **測試設計**：設計正常、邊界、異常與回歸情境，並對應自動化與手動驗證。
- **Git Diff 審查**：分別檢查 Spec／範圍與 Standards／工程品質，驗證並去重後使用目前需求對話內穩定的 `REV-*` 編號、高／中／低嚴重度與狀態追蹤問題。預設由兩位獨立 Reviewer 分工。可證明無影響的純註解、排版或展示文案可由主代理自審。受限時補查並揭露限制。先核對證據並查完適用範圍，可回報零項。先給一次結論，再列必要的問題、待確認事項、驗證限制與剩餘風險。低等級不自動修復。獲授權後最多一次集中修復，修後由新的審查者完整複審一次，剩餘問題列出交由使用者決定。
- **完整流程**：先完成計畫、測試設計與適用的接口契約，整包核准後實作，再驗證、回填執行證據與審查完整 Diff。
- **風險與授權**　規劃時區分動工前提和後續聯調準備。兩軸依實際呼叫路徑檢查風險。只有具備相應授權及直接因果證據，才可在同倉一般清單外做必要測試適配或最小回歸修復。明示限制、唯讀與委派上限仍有效。
- **執行紀錄**　可用 Python 3 標準庫[唯讀檢查計畫包](skills/ai-development-workflow/references/plan-package.md#唯讀校驗)。舊包不必改寫，缺少 Python 或證據有歧義時人工核對並揭露限制。整組摘要不能證明逐例通過。交付時分清本地快照、後續版本、當前失敗與歷史失敗。

### 從現有工作開始

| 你手上的任務 | 可以這樣說 | 會得到什麼 |
| --- | --- | --- |
| 有一個 MR 想找問題 | 「以目標分支為基準，審查這個 MR。」 | 唯讀審查及問題清單。 |
| 想一併修正 MR 內的問題 | 「審查並修復這個 MR。」 | 預設集中修復已確認且在範圍內的高、中等級問題，執行相關測試並複審完整 Diff。變更對外合同、擴大範圍、破壞性操作或偏離核准計畫的項目另行確認。 |
| 只需要分工 | 「兩位工程師，一位只剩一天，先討論交接。」 | 直接整理責任、依賴與待決事項。若之後要求開工，先核對可核准的計畫版本。 |
| 已有 Matt 或 Superpowers 的 spec | 「依這份 spec，只做測試設計。」 | 一份引用原始需求的 `test-design.md`，列出驗收條件、案例、關鍵斷言和驗證方式。有對應草稿包就沿用；日後進入完整流程時，在同一需求的未核准草稿目錄補齊計畫包並送交核准。 |

</details>

## 完整流程

完整流程先確認交付範圍，核准後才執行。測試失敗時先找出原因，修復後重新驗證。尚未取得修復授權時，先回報審查發現。

![確認需求、核准計畫、依序實作、驗證與複審。修復後重驗，範圍變更須重新核准。](docs/images/workflow.zh-TW.svg)

缺少有效核准或必要輸入時，工作流會暫停。核准後的正式文件保持不變，執行結果寫入 `execution.json`。若範圍、接口或實作步驟有變，需建立新計畫包並重新核准。身分核對、工作區隔離與恢復規則見[計畫包合同](skills/ai-development-workflow/references/plan-package.md)。

- **小型修復**可精簡文件，仍需核准與驗證。
- **恢復任務**時，先核對指定計畫的執行身分和工作區。
- **並行分析**限於已授權且彼此獨立的唯讀工作。同一計畫的實作依序進行。
- **文件核對**在規劃時與驗證後各進行一次，涵蓋模組文件和索引。
- **複審不會自動提交**。本機提交依核准策略執行。

## 需求計畫特性

每份新計畫有六個核心檔案。只有需要接口契約或派生任務時，才會建立 `contracts/` 或 `tasks/`。

```text
docs/plans/YYYY-MM-DD-<topic>/
├── design.md
├── delivery.md
├── implementation.md
├── test-design.md
├── manifest.json
├── execution.json
├── contracts/                 # 條件式，按需建立接口文件
│   ├── api.md
│   ├── operation.request.schema.json
│   └── operation.response.schema.json
└── tasks/                     # 條件式，從核准計畫派生
    └── S-01.md
```

| 文件 | 用途 |
| --- | --- |
| `design.md` | 背景、選定方案、架構、資料流與接口 |
| `delivery.md` | 範圍、現況證據、`AC-*` 與驗收條件 |
| `implementation.md` | 精確檔案、逐步操作、命令、預期結果與依賴；執行者從這裡開始 |
| `test-design.md` | 測試矩陣、資料、斷言與預計 `RUN-*` 驗證方式 |
| `manifest.json` | 核准身份、正式文件 SHA-256 與執行策略 |
| `execution.json` | 實際狀態、命令、自動化／人工驗收證據、偏差與結果 |

<details>
<summary>接口契約、任務派生與驗收追蹤</summary>

- `contracts/`：只有接口新增或變更、且沒有既有權威來源時才建立；已有來源保存精確引用與版本。Schema提供中文字段說明、型別正確的示例及適用的Apifox Mock，同一契約用於實作驗收。詳見[接口契約與驗收](skills/ai-development-workflow/references/api-contract.md)。
- `tasks/`：預設不生成；並行、跨會話、跨倉庫或高風險隔離有需要時，才從已核准計畫派生。
- `docs/plans/` 是Git忽略的過程產物，不得提交。舊平鋪計畫只讀相容，不自動搬移或刪除；實作前補成新包並重新核准。
- 小型需求保持緊湊。舊平鋪格式的六個核心標題只保留歷史讀取語義；新包按文件職責拆分，符合條件的小型測試設計可用五個核心標題。
- 以 `AC-* → S-* → T-* → D-*／RUN-*` 串接驗收、Task、案例、資料與驗證。詳細方法見[需求計畫](skills/ai-development-workflow/references/requirement-plan.md)與[測試設計](skills/ai-development-workflow/references/test-design.md)。

</details>

## 外部工作流整合

同一需求由一個工作流統籌。原生流程可獨立運作，外部 Skill 只在適用且通過檢查時承接指定階段。

![Codex 或 Claude Code 透過工作流選用內建能力或經核准的外部 Skill，最後核對交付證據。](docs/images/architecture.zh-TW.svg)

例如，Superpowers 可依核准計畫協助實作，`agents-doc-maintainer` 可協助維護模組文件。沒有合適的外部能力時，使用原生流程。

<details>
<summary>能力選用、交接與權限限制</summary>

- 主動發現僅接受平台本輪提供的 Skill catalog metadata；顯式調用上下文沿用目前任務已實際調用的能力。發現不等於啟用，不掃描本機安裝。
- 待核驗能力為零／一／多項時按需展開；metadata 初篩不直接建立候選，先核驗可用性、授權、副作用、所有權與可驗證增益。沒有合格能力時使用原生流程。
- Model-invoked能力依平台合同調用；User-invoked能力提供一項目前平台可執行的顯式調用指示並暫停，返回後重新驗證。只有使用者需要行動、授權、裁決或跨任務恢復時才顯示必要交接。
- 跨 Provider 能力組合須有不重疊的能力槽或明確上下游，並具備產物交接合同；正式產物只有一個可寫所有者。計畫足以直接執行時不預設產生 tickets；單一工作流已完整覆蓋需求時退出多餘橋接。
- 整合不會自動安裝、setup、初始化、提交、封存、刪除、遠端寫入或發布。本機提交依核准策略執行。push、PR、merge、release、部署及其他遠端寫入仍需獨立授權。

Superpowers 可讀取 `implementation.md`，通過[相容性矩陣](skills/ai-development-workflow/references/plan-package.md#superpowers-相容性矩陣)後按核准模式執行。完整規則見 [Skill 編排合同](skills/ai-development-workflow/references/skill-orchestration.md)與 [Provider 整合](skills/ai-development-workflow/references/workflow-integration.md)。

</details>

## 參考計時與提效

- AI 協作成效與參考計時預設關閉；只有使用者明確要求 AI 成效／提效，或目標倉庫政策要求時才啟用。
- 選用的計時工具只用 Python 3 標準函式庫，在本機記錄起訖時間。等待使用者或 CI 時暫停，不啟動背景服務、不上傳資料。沒有 Python 時，核心流程仍可繼續。
- 實作前鎖定對應範圍的 PERT 基準。只有覆蓋完整且可比時才輸出參考工時節省比例。局部範圍、部分或未知覆蓋如實標示，不能推為整案提效。
- 成效只量化時間；不收集、不估算、不輸出 Token 用量。新增範圍分段記錄，新對話不續接舊計量。

已啟用計時且已鎖定基準時，可以這樣要求回填。

```text
請依已鎖定的 PERT 基準與本機計量摘要回填 AI 協作成效。
如果覆蓋不完整，請列出缺口，勿推算整案提效。
```

命令、ActivityWatch 選用與回填方式見[參考計時指南](skills/ai-development-workflow/references/reference-timing.md)。

## 進階安裝與更新

<details>
<summary>全域安裝與其他安裝方式</summary>

若要直接全域安裝到 Codex 與 Claude Code，可使用非互動命令：

```bash
npx skills add https://github.com/xiewxin/ai-development-workflow-skill.git \
  --skill ai-development-workflow \
  -g -a codex -a claude-code -y
```

安裝後重新開啟對話，讓工具載入新的 Skill。

### 交給 AI 安裝

可以將以下內容直接交給支援命令執行的 AI 工具：

```text
請參考 https://github.com/xiewxin/ai-development-workflow-skill#安裝，
幫我安裝 Skill：ai-development-workflow。
若我尚未指定，請先依序確認要安裝到哪些 AI 工具，以及安裝到目前專案或全域環境。
```

代理應先檢查 `npx` 是否可用；確認 AI 工具與安裝範圍後，再以包含 `-a`、必要時的 `-g`，以及 `-y` 的 `npx skills add` 命令完成安裝，不應未經確認直接採用預設值。

### Codex 官方安裝器

可使用 Codex 內建的官方 `skill-installer` 從 `xiewxin/ai-development-workflow-skill` 安裝 `skills/ai-development-workflow`：

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-installer/scripts/install-skill-from-github.py" \
  --repo xiewxin/ai-development-workflow-skill \
  --path skills/ai-development-workflow
```

### 手動複製

首次安裝時，在本倉庫根目錄執行對應工具的命令。若目的目錄已存在，請改用下方的更新說明。

**Codex**

```bash
mkdir -p ~/.codex/skills
cp -R skills/ai-development-workflow ~/.codex/skills/ai-development-workflow
```

**Claude Code**

```bash
mkdir -p ~/.claude/skills
cp -R skills/ai-development-workflow ~/.claude/skills/ai-development-workflow
```

`SKILL.md` 遵循 Agent Skills 格式，Codex 與 Claude Code 共用同一份內容，無需維護兩份 Skill。

</details>

<details>
<summary>技術與相容性</summary>

- Skill 格式：Agent Skills（`SKILL.md`）
- 支援工具：Codex、Claude Code
- 文件格式：Markdown、JSON、JSON Schema、YAML
- 發布驗證：Bash、Python 3 標準函式庫
- 版本管理與審查：Git

</details>

<details>
<summary>更新已安裝的 Skill</summary>

若透過 skills CLI 安裝，請依安裝範圍選擇命令。

**專案安裝**（在專案根目錄執行）

```bash
npx skills update ai-development-workflow -p
```

**全域安裝**

```bash
npx skills update ai-development-workflow -g
```

手動安裝時，取得最新版本並檢視差異，再以新的 `skills/ai-development-workflow` 取代本機同名目錄。更新後重新開啟對話，讓工具載入新版本。

</details>

## 發布前驗證

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
bash tests/test-validate-publication.sh
bash scripts/validate-publication.sh
git diff --check
```

<details>
<summary>驗證範圍與語言 allowlist</summary>

validator 在倉庫模式掃描公開工作目錄（排除 `.git`、`.idea` 及明確定義為 Git 忽略過程產物的 `docs/plans/`、`docs/specs/`），檢查 Skill 結構、元資料、參考計時腳本、Markdown 相對連結、計畫包 Markdown／JSON 範本、可選 AI 成效範本的完整欄位、繁體中文及疑似敏感資訊。其他相似目錄不會被排除；錯誤只列出相對路徑、規則與必要行號，不回顯命中內容。

Skill 執行時的互動語言跟隨使用者，文件與程式碼跟隨目標倉庫規範；本倉庫 publication validator 的繁體中文檢查只保護本倉庫公開文件，不會把繁體中文強制套用到其他目標倉庫。

這些檢查驗證公開文件、範本與validator行為；真實接口、Provider調用、外部核准及工作區隔離仍須在對應任務中取得證據。Schema示例或Mock通過，不代表真實實作已通過驗收。

### 語言 allowlist

若公開的固定外部合同必須保留原始詞彙，可在本機根目錄建立 `.publication-language-allowlist`，每行格式為：

```text
<相對檔案路徑>|<完整固定合同詞>
```

空行與以 `#` 開頭的說明會被忽略。allowlist 只放行指定檔案的指定語言詞；憑證、個資、內部網路與本機路徑等安全規則仍會阻擋。此檔案只留在本機，不應發布。

</details>

## 安全與隱私

- 公開範例僅使用虛構、中立資料；請勿提交真實業務資料、個資、憑證、內部網址或本機路徑。
- 發布檢查僅為輔助，不能取代人工差異審查與 GitHub Secret Scanning。

## License

本專案採用 [MIT License](LICENSE)。
