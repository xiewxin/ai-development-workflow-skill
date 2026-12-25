# 計畫包合同

本文件定義需求級計畫包的身份、產物職責、核准、執行交接與相容讀取。新生成內容只使用目錄式計畫包；舊平鋪文件只作受限相容讀取，不自動移動或刪除。

## 固定路徑與生命週期

每個需求使用一個穩定目錄：

```text
docs/plans/YYYY-MM-DD-<topic>/
├── design.md
├── delivery.md
├── implementation.md
├── test-design.md
├── manifest.json
├── execution.json
├── contracts/             # 條件式；沒有既有權威契約且有接口變更時生成
└── tasks/                 # 條件式；預設不生成
```

`topic` 使用簡短 kebab-case。已有同一需求的未核准草稿時沿用原目錄。若草稿只有獨立的 `test-design.md`，進入完整流程時保留其案例與需求引用，在原處補齊其餘包內文件並送交整包核准。新建或改版時，若同名目錄屬於已核准的計畫、歷史版本或另一需求，保留原目錄，另建 `-v2`、`-v3`。`docs/plans/` 是 Git 忽略的過程產物，不得提交；公開 Skill、PR 與 release 不攜帶實際需求計畫包。

生命週期分為：

1. **草擬**：建立四份 Markdown 正式產物，依[核准清單範本](../assets/manifest-template.json)與[執行紀錄範本](../assets/execution-template.json)建立兩份 JSON。尚未計算摘要時，四個 `files.*.sha256` 與 `manifest_sha256` 保留範本的字串占位符 `{{INPUT:64-lowercase-hex}}`；執行狀態為 `not_started`。核准與最終化時依下方流程填入對應的實際摘要。
2. **已核准、待最終化**：一次確認四份文件的 SHA-256 與 `execution_mode`、`worktree_policy`、`commit_policy`；按已核准條件機械派生 Task 後最終化 manifest。
3. **執行中**：執行者先驗證外部核准紀錄、最終 manifest 與檔案雜湊，再以 `implementation.md` 為唯一執行入口，只把實際狀態寫入 `execution.json`。
4. **已完成或已取代**：完成後保留證據；已核准內容變更需在新目錄退回草擬並重新核准，不覆寫既有核准身份。取代關係記在新包的來源引用與舊包的 execution 偏差紀錄。

## 產物的單一職責

每項事實只有一個唯一事實來源；其他文件使用精確相對路徑與穩定 ID 引用，不複製全文。

`test-design.md` 是 `RUN-*` 驗證命令的唯一來源；為保持單一入口可直接執行，implementation 以 RUN ID 標記機械摘錄的完整命令與 Expected，核准前逐字對帳，不能獨立改寫。非測試的實作／Git 操作由 implementation 擁有。需要改驗證命令時先改 test-design 的新版本草稿，再同步摘錄，一起重新核准。

| 產物 | 唯一擁有內容 | 不擁有內容 |
| --- | --- | --- |
| `design.md` | 做什麼、為什麼、架構與資料流、介面、替代方案、設計風險、非目標 | 任務步驟、執行命令、實際結果 |
| `delivery.md` | [需求來源](requirement-plan.md#需求來源交接)、目標、範圍、現況證據、`AC-*`、交付風險、文件處置、最終驗收 | 架構論證、逐步實作、詳細測試案例 |
| `implementation.md` | 可直接執行的任務、完整程式碼、精確路徑與命令、Expected、Interfaces、依賴、`AC-*／S-*／T-*` 映射 | 重述需求背景、設計替代方案、實際執行結果 |
| `test-design.md` | 測試矩陣、邊界、資料、關鍵斷言、`T-*／D-*／RUN-*`、驗證命令 | 實作步驟、架構決策、實際執行狀態 |
| `manifest.json` | 計畫包身份、核准狀態、四份正式文件 SHA-256、執行與授權策略 | 命令輸出、動態任務進度 |
| `execution.json` | 實際任務狀態、命令、測試結果、commit SHA、偏差與完成時間 | 修改核准計畫或反向成為需求來源 |

需要改變範圍、合同、方案、驗收或實作步驟時，在新版本草稿更新擁有該事實的文件及其引用，再重新計算全部正式文件 SHA-256 並核准。只修正 `execution.json` 的觀測結果不需要重批計畫。核准後不得勾選正式文件內的 checkbox、修改設計狀態或把 Provider ledger 回填到正式 Markdown；checkbox 表示預定步驟，完成狀態只記在 execution。

## implementation.md 執行合同

`implementation.md` 是所有執行型工作流的統一入口，格式可供 `superpowers:executing-plans` 與 `superpowers:subagent-driven-development` 直接讀取，不需要格式轉換；是否可啟用仍須通過下方相容性矩陣。其他 Provider 只透過中立執行合同讀取它；本 Skill 不因此成為程式碼執行器。

每個 Task 是可被新執行者獨立理解、驗證與審查的最小交付單位：

- 每個操作約 2–5 分鐘，使用 checkbox 追蹤。
- 列出精確檔案路徑；修改既有檔案時附 symbol 或可驗證定位。
- 程式碼步驟提供完整可用內容，不使用 `TBD`、`TODO`、省略號或「同前」。
- 每個命令附精確工作目錄、命令及 Expected；Expected 必須能判定成功或正確的 RED 失敗。
- 每個 Task 列出 Interfaces、Dependencies、allowed files，以及 `AC-*／S-*／T-*` 映射。
- 把目標倉庫已確認且適用的分層與命名限制寫入對應 Task，列明適用的檔案或符號及可從 Diff 判定的條件。在該 Task 的第一次 Diff 審查逐項核對。
- 每個 Task 首次寫入前記錄 HEAD 及 staged／unstaged／untracked 清單；Task Diff review 分別檢查這三種狀態，實際讀取新增檔案，並對照 Task 起始基線歸屬變更，不能把空的 unstaged diff 當作審查通過。
- 依 TDD 排列 RED → 驗證正確失敗 → GREEN → 驗證通過 → refactor；每個 Task 結束前審查該 Task Diff。
- 最後執行完整累計驗證、完整 Diff 範圍對帳與最終審查。
- 若核准的 `commit_policy` 允許本地逐 Task commit，commit 步驟可包含在各 Task；否則不得臨時新增 commit。

## 計畫身份與核准

請使用者開工前，先在包外呈現包 ID、可供檢閱的正式文件與已列契約、各檔 SHA-256、來源基線、執行 ID 及三項策略。使用者對該版本明確表示「開始」即可作為此次核准。由協調者完成下列最終化、收據與領用步驟，首次寫入產品程式或測試前，在 execution 記錄基線及開始狀態。若使用者只看過分工或排期草稿，先補齊並一次呈現可核准版本；後續機械核對由協調者處理。

`manifest.json` 的 `plan_package_id` 識別一個核准版本。首次建立時產生並保持不變；重新核准時使用新目錄與新的 plan_package_id，保留舊包原始位元組。核准與最終化順序：

1. 確認四份正式 Markdown 已無未決策占位符，且相互引用可解析。
2. 以檔案原始位元組計算 SHA-256；不得在雜湊前改換換行、編碼或格式化。
3. 在使用者可見、位於包外的外部核准紀錄中綁定包 ID、四份檔案雜湊、三項策略、`source_revision`（核准時完整 Git commit SHA）與唯一 `execution_id`；`approval_record` 在核准時固定指向核准、收據與領用狀態的唯一紀錄位置，預設為目前對話，`approved_at` 記錄核准時間。若原需求核准來自唯讀 tracker，在目前對話引用其核准來源，不把後續狀態拆到另一個未被 manifest 指定的位置。只有 manifest 自稱 approved 不能證明核准。核准基線須可取得；未提交變更不能冒充 source revision 的一部分，與計畫輸入重疊時先解決身份差異再核准。
4. 先核准四份正式文件與執行策略，再機械派生符合已核准條件的 Task 並填入 `derived_tasks`。不增加步驟、權限或範圍的精確摘錄不需要第二次內容核准；需要新決策時停止並重新核准。沒有 Task 時保留空陣列。
5. 把 push、PR、merge、release、publish、deploy、remote_write、api_mutation 固定標記為 `separate_authorization`；本地 commit 只有在 `commit_policy` 明示時才屬整包授權。
6. 驗證派生項後填寫 `finalized_at`；對完成的 `manifest.json` 計算 SHA-256，供 `execution.json.manifest_sha256` 綁定，並把包 ID 與最終 digest 回報至 approval_record 指定的紀錄作為交接收據。預設回報目前對話；tracker 寫入另需授權。若選用 tracker 作為紀錄位置，每一次 tracker／API 狀態寫入（包含 active、claimed、completed、superseded、revoked）都必須在動作前取得針對該次寫入的明確獨立授權；最初核准不能打包涵蓋後續寫入，execution、worktree、commit 三項策略也不授權此副作用。沒有該次授權時停止該寫入，不能自行改換狀態來源規避。收據是核准內容的機械最終化，不是新增內容核准；manifest 不自我引用，execution 也不是核准錨點。

只有 `finalized_at` 不是 `null` 且外部收據可核對才可執行。任何正式文件雜湊不符、狀態不是 `approved`、執行策略缺失、核准紀錄不可取得或外部動作被錯誤標為已授權時，都不得開始執行。核准後不可原地重算 manifest 或重新填寫 finalized_at 來合理化差異。

每個 execution_id 使用一次性執行收據；最終 digest 收據的初始狀態為 `active`。首次開始前，協調者須讀取同一核准紀錄的最新外部狀態，並追加 `claimed` 收據，綁定 execution_id、manifest digest、source_revision 與目標 worktree 身份；追加後回讀確認，才可執行。`active` 僅能被同一協調者領用一次，重複／併發領用或狀態無法判定時停止；沒有原子領用能力的對話只允許單一協調者，不得跨會話併發執行同一包。

恢復執行必須是同一 execution_id、同一 worktree 與同一動態 execution 紀錄，且最新狀態仍為 `claimed`；不得以新建 execution.json 重置進度。完成後追加 `completed`，取代時在舊包外部紀錄追加 `superseded` 並引用新包 ID，撤銷時追加 `revoked`；三者皆不得重用。舊 manifest 保持原始 approved 位元組，效力由最新外部狀態決定。重新 materialize 到另一 worktree、重跑已完成包或無法核對外部狀態時，需要新包與新核准，不得憑舊 digest 啟動。以上收據預設寫在目前對話；遠端狀態寫入同樣受明確授權限制。

**恢復摘要**只讀指定計畫。依本節收據規則區分草稿待核准、可首次領用、可恢復或必須停止。恢復時重驗每項偏差的授權、限制與因果證據，不從既有修改推定授權。恢復前逐項核對外部最新 claimed、包與檔案摘要、execution_id、原工作區、原始基線與提交鏈、實際差異、測試和前置任務證據。證據不一致時列出缺口並停止，不重設進度。回報已完成項與證據、下一個可做步驟和阻礙。明確要求繼續且核對通過才能寫入。不得掃描其他會話、自選最新目錄、重用終態收據或另建進度檔。

## Worktree materialization

批准計畫可 materialize 到隔離 worktree，但不是一般目錄的無條件複製：

1. 先建立或確認同一倉庫的目標隔離 worktree，再做 materialization，最後才啟動執行型 Skill；Git 忽略的包不會隨 worktree checkout 出現。複製前核對外部核准紀錄及收據，在來源倉庫重新計算四份正式文件 SHA-256，並逐項驗證派生 Task 的內容 SHA、父 implementation SHA 與 schema。
2. 僅允許複製 manifest 列出的四份正式文件、`manifest.json` 及 `contract_files` 中的接口契約；`execution.json` 在目標 worktree 依範本建立新的未開始狀態。條件式 Task 只有列入 manifest 的 `derived_tasks` 才可複製。
3. 目標必須是同一倉庫的隔離 worktree，且使用相同相對路徑 `docs/plans/YYYY-MM-DD-<topic>/`。用 Git common directory 身份確認同倉庫；首次實作前目標 HEAD 必須等於 source_revision，且新隔離 worktree 的 tracked／untracked 工作內容須為乾淨基線（忽略的計畫包除外）。不得把錯誤或過時分支的 HEAD 記成 execution base 來放行。驗證來源與目標所有路徑元件，拒絕符號連結、非一般檔案、路徑穿越與逃離包根目錄的解析結果。目標已存在時停止，不覆蓋或合併；既有包恢復執行走身份重驗而非重新 materialize。
4. 複製後再次重新計算 SHA-256，逐項驗證四份文件、每個派生 Task 與 manifest，並把已核對外部收據的目標 manifest SHA 寫入新的 `execution.json`。
5. 執行前第三次驗證核准狀態、全部 allowlist 檔案 SHA、執行模式、worktree 與 commit 策略。複製驗證到執行之間若檔案再變動，停止交接並重驗，不沿用舊結果。

不得複製秘密、憑證、個資、未核准文件、allowlist 以外的檔案或既有動態 `execution.json`。來源或目標驗證失敗時停止，不以重新產生 manifest 掩蓋差異。

## 條件式 tasks/

預設不生成 `tasks/`。只有符合至少一項可驗證條件時，才從已核准的 `implementation.md` 派生 Task 執行包：並行執行、跨會話交接、跨倉庫協調，或高風險隔離。

每個 Task 文件必須綁定父計畫相對路徑、父 `implementation.md` SHA-256、Task ID、`AC-*`、依賴與 allowed files。它只摘錄執行該 Task 所需的精確步驟與引用，是派生執行包，不是第二份事實來源；設計、範圍或驗收變更必須回到父計畫重新核准。Task 檔名使用 `tasks/<task-id>.md`，並列入 `manifest.json.derived_tasks`。

派生包也須攜帶下述 Provider bridge 要求的完整必要上下文，以及父 Task 的 Evidence handoff；使用 [Task 範本](../assets/task-template.md) 的對應槽位機械摘錄並記錄來源定位。動態依賴結果不抄成核准事實，只引用同一 execution 的實際紀錄。所有有依賴的 Task（包含未派生者）啟動前，須核對各前置 Task 已 completed、測試與 Task Diff review 通過、所需介面／產物可用，且具備 commit_policy 要求的真實 commit；在 execution 保存核對證據。缺失、pending 或不符時停止，不能因程式碼已存在就放行。

`derived_tasks` 的每個項目固定包含 `task_id`、`path`、Task 檔案 `sha256` 與 `parent_implementation_sha256`；空陣列表示沒有批准任何派生 Task。執行者不得只靠目錄掃描發現或加入 Task。

`derived_tasks` 必須是陣列。Task ID 使用 `S-` 加至少兩位數；ID 與 path 都不得重複；path 只能是與該 ID 完全相符的 `tasks/S-01.md` 形式，禁止絕對路徑、反斜線、空元件與 `..`。兩個 digest 都必須是 64 位小寫十六進位，父 digest 必須等於 manifest 中的 implementation SHA。來源與目標的 tasks 目錄及檔案均不得為符號連結；解析後必須仍位於該包內。派生內容須逐項對回父 Task 的步驟、AC、依賴與 allowed files；雜湊相等只能證明位元組相同，不能代替此內容對帳。

派生 Task 不授予額外寫入權。單一 execution_id 只綁定一個工作區，同一計畫只允許一個實作寫入者依序工作。

`execution.json` 預設由協調者回填，任一時刻只能有一位寫入者。若明確委派實作代理回填，須依[回填交接規則](#自動化與人工觀測)在 brief 中指定唯一寫入者及交還時點。委派期間僅該代理可寫入，交還後由協調者接手。

獨立需求若同時寫入，各自使用已核准的計畫、執行身份與隔離 worktree，仍須通過[並行資格檢查](requirement-plan.md#實作切片與-wide-refactor)。不得將相依切片拆成多個計畫規避限制。整合前核對來源基線與完整差異，發現衝突先停。獲授權整合後重跑累計驗證與完整審查。

## execution.json 回填

執行者在每個命令完成後立即記錄實際命令、工作目錄、時間、exit code 與結果摘要；測試另記 `T-*`／`RUN-*`、實際結果與證據。整組摘要有略過項目時，逐項標明未執行的情境，與摘要核對後再交接。若筆數無法對應，先保留差異，不推定全部通過。每個 Task 記錄狀態、實際變更檔案、Task Diff review 結果及 commit SHA；未 commit 時填 `null`，不可虛構。

開始實作前確認 Git HEAD 等於已核准的 source_revision，再記錄為 `base_commit_sha`，並把既有 staged、unstaged、untracked 檔案清單記入首次命令證據；current-checkout 也遵守相同 revision 與重疊變更檢查。恢復同一次執行時允許已記錄的本地 Task commits，須核對基線祖先關係、完整 commit／Diff 鏈與外部 claimed 收據，不能套用首次執行的空白狀態。完整 Diff review 必須涵蓋此基線之後的已提交與未提交變更，另行檢查未追蹤的新檔案；不能只審查最後一次 commit 或目前未提交 Diff。

發生偏差時先記錄原步驟、新事實、影響與是否需要重新核准。先依[計畫偏差判定](#計畫偏差判定)處理。命令失敗時保留原始證據。符合 B 類且原驗證仍適用時，協調者可在既有授權內最小修復，按原驗證條件重跑原命令並記錄新實例。需要換命令時只用已核准且符合觸發條件的替代步驟，沒有則停相關項。最終累計驗證、完整 Diff review 與剩餘風險也只寫入 `execution.json`，不回寫成核准計畫事實。

測試情境 ID 使用 T- 加至少兩位數，可接英文字母區分子情境，例如 T-08a。Task 與計畫 `planned_run_id` 分別使用 S- 或 RUN- 加至少兩位數，不加字母。實際 `run_id` 可沿用數字 RUN，或使用最長 64 字元、大寫英文字母開頭的名稱。每段只含大寫英文字母和數字，段間用一個短橫線，首段 RUN 保留給正式編號。例如 QA-FINAL 和 REV012-SUITE-REPEAT。交接時保留完整編號，不重編歷史實例。

每個 commands 項目固定包含 `run_id`、`planned_run_id`、`workdir`、`actual`、`recorded_at`、`exit_code`、`result`；每個 tests 項目包含 `test_id`、`run_id`、`actual`、`recorded_at`、`evidence`、`status`。`run_id` 是單次觀測的唯一 ID，在全部 Task commands 與 cumulative_verification 中不得重複；RED、GREEN、重試或再次累計驗證分配不同 run_id，`planned_run_id` 指回測試設計的原始 RUN ID（非測試操作為 null）。test.run_id 必須引用同一 Task 內存在的觀測 run_id，不能懸空或用 planned_run_id 代替觀測。尚未執行的觀測值為 `null`，不得保留生成占位符。`cumulative_verification` 使用相同 commands 結構；`final_commit_sha` 記錄 final-local-commit 的 SHA，逐 Task SHA 留在該 Task。commit 成功後才讀取 Git SHA 並回填。`deviations` 每項記錄 `task_id`、`original_step`、`new_fact`、`impact`、`requires_reapproval` 與 `resolution`。JSON 只接受固定 schema 欄位；唯一可選頂層欄位 `ai_collaboration` 為字串陣列，保存已明確啟用的計量摘要與證據索引。觀測的可選欄位見下節；狀態值與型別依 JSON 範本及發布檢查的 schema 約束。

### 計畫偏差判定

將每個變更區塊對回 AC、Task、測試、檔案與原授權。不得因檔案在清單內就順手修改同檔其他業務邏輯。以下分類不改寫正式文件或授權，沒有計畫的獨立審查仍依入口判定修復權限。

- **A 類，等效細節**。在授權和原步驟留白內選擇局部命名或有據等效的既有函式，不增加副作用。記錄後繼續。
- **B 類，必要適配或新增回歸修復**。限同一倉庫。已獲對應實作授權時可最小適配必要測試檔案，已獲對應修復授權時可最小修復本次引入的回歸。須由本次 Diff、呼叫路徑及同條件可比的失敗證據確認直接因果，維持原驗收、預期行為及斷言強度。全部成立才可超出一般計畫檔案清單。先在 `deviations` 記原步驟、新事實、影響、授權來源、因果依據與檔案，`requires_reapproval` 為 false。完成後在 `resolution` 附處置與驗證實例，列入 Task 檔案與完整審查。不得冒稱另獲核准。
- **C 類，實質變更**。改動需求、AC、接口合同、既有行為、方案、指定實作步驟、權限、執行策略或副作用時，先停相關項，記錄影響並重新核准。無相依的授權項可繼續。變更正式內容須用新包。

使用者明示限制、明確排他的檔案清單、唯讀審查與外部委派上限始終優先。外部執行者遇清單外需求須交還協調者。不可跨倉套用 B、削弱斷言、順手修歷史問題、改不可變文件或越權寫入遠端。因果或授權不明只提報並停相關修改。推測性防禦先說明具體失效、發生機率的依據或未知、實作與維護成本，取得同意後才納入。必要邊界校驗照常保留。

只有已核准的替代 RUN 可在指定觸發條件成立時使用。先核對工作目錄、環境、覆蓋、斷言與通過標準等效，保留原始失敗與實際觀測。測試揭露行為錯誤時不得改跑較弱的案例。偏差寫入 deviations，交付時摘要原步驟、新事實、影響、處置與剩餘風險。

### 唯讀校驗

任務結束、修復後及交付前，依當前階段對帳。有 Python 3 時可用[本機校驗器](../scripts/validate_execution.py)。下例從 Skill 原始碼倉庫根目錄呼叫，安裝後改用實際腳本和目標包路徑。也可直接指定包內的 `execution.json`。

```sh
python3 -B skills/ai-development-workflow/scripts/validate_execution.py docs/plans/2026-01-01-example --stage task --task S-01
```

修復後改用 `--stage repair --task S-01`，逐一核對受影響的任務。交付用 `--stage delivery`（預設），不帶任務參數。所有階段檢查全包結構矛盾、版本及摘要。任務階段只要求指定任務完成，交付再核對全部任務與累計驗證。工具不執行紀錄內的命令，也不寫入包。

| 結果 | 處置 |
| --- | --- |
| `INVALID`（1） | 格式、摘要、引用或完成聲明有明確矛盾，定位原始紀錄。不得重算核准摘要掩蓋異動 |
| `INCOMPLETE`（2） | 階段未完成、證據不充分或無法自動解讀。保留舊包原文，人工核對並報告缺口 |
| `OK`（0） | 僅本階段的機械檢查通過。仍須驗證外部核准、真實版本、證據內容與完整驗收範圍 |

新紀錄將可確認的成功寫為 `passed`，或使用如 `3 passed, 0 failed, 0 skipped` 的完整三項統計。保留真實失敗、略過與未執行狀態，保留原始輸出供核對。工具分開核對結果、數量與逐例證據。數量口徑不同、未識別的摘要或只有整組證據時，不由總數推論逐例通過。人工觀測的 `evidence` 用 `來源#實例`，逐例用 `來源#實例/情境`。來源是可核對的相對定位，使用英數、底線、點、斜線及短橫線，各段不可為空、`.` 或 `..`。工具只檢查索引形式，不讀取索引目標。無原件不得編造定位。參考[測試清單](test-design.md#交付測試清單)與[多任務範例](examples.md#多任務復測)。

無 Python、無法執行或使用非標準歷史版式時，逐項人工核對身份與原始摘要、授權及偏差、同任務映射和驗證方式、實例唯一性、歷史失敗與等效重試、未跑及略過、逐例原件、同環境基線、各累計命令和最終審查。說明哪些由人工核實、哪些無法確認及腳本是否執行。無法核實的項目保持未驗，不為取得通過而重寫歷史。

### 收尾與等待測試前對帳

提測前從基線到最終 Diff 逐項核對改變的可觀察行為。若變更影響誰能取得資料或收到通知，從資格判定前輸入同一批候選人，比對變更前後的完整結果集合。新規則有命中與排除兩類時，樣本須涵蓋兩類；若新規則一律納入或一律排除，選入原先結果會改變的對象，斷言最終集合為全部候選人或空集合。依測試設計定位實際結果及待驗項；發現缺案時依計畫版本規則處理，再交付對應版本給測試。

收尾、交接或回報「等待測試／聯調」前，唯一寫入者將最新可核對證據與 execution 的 Task、外部依賴、累計驗證及 `remaining_risks` 對帳。已解除的依賴不再寫成待交付；已執行的受控批次如實記錄環境、結果與證據，未執行的驗證仍保留。觀測依既有 schema 回填，不新增等待測試狀態值、第二份進度文件或回填到核准文件；尚未取得的證據列為缺口。

提交、後續聯調與交接時，核對本地快照及後續分支、版本、環境和實際執行 ID。只按 `commit_policy` 記錄本次提交，後續 SHA 不得補作 `final_commit_sha`。原版本遲到的證據依單一寫入者規則記實際記錄時間，保留原始失敗和 `finished_at`。不重開終態收據。新版本的實測依既有交接來源另行追溯，不沿用舊版本的通過結論。

先用一句話說明本階段結論、當前阻斷和關鍵未驗項。依實際證據選列審查、專項、靜態分析、全量、同環境基線差異、聯調、待測與生產狀態。歷史失敗另列，基線不可比時明示，不能據此排除新增回歸。部署成功不代表驗收通過。沿用同一份交付說明，分清實作、測試／聯調、API 受理、裝置效果與正式上線的實際狀態。等待測試不代表驗收或 completed；API 受理不代表裝置效果已確認。manifest 或外部核准證據不完整時，如實揭露身份缺口，按既有核准規則處理後續執行，不把觀測回填當成核准，也不補造歷史核准或收據。

### 自動化與人工觀測

`commands` 保留既有欄位與名稱，承載實際命令或人工驗證觀測。可選 `kind` 為 `command`（省略時同義，既有 v1 紀錄不用轉換）或 `manual`，不新增頂層集合。自動化觀測保持真實命令和整數 exit_code；不得為已執行命令填 null。

只有原測試設計已指定人工方式時，使用 `kind=manual`。其 `actual` 記錄實際操作／判定步驟，`workdir` 記錄對應驗證上下文的相對位置，`recorded_at` 是實際記錄時間，`exit_code` 固定 null，不捏造進程退出碼。`result` 只接受 `not_run|passed|failed|blocked`；已觀測時必須另有非空 `evidence` 定位截圖、檢查表或其他可核對記錄。未執行時 actual、recorded_at、exit_code 均為 null，evidence 為 null 或省略。tests 仍以 run_id 引用該觀測並保存自己的結果與證據；不能引用其他 Task 的觀測，也不能用無關成功命令替代驗收。

```json
{
  "kind": "manual",
  "run_id": "RUN-02",
  "planned_run_id": "RUN-01",
  "workdir": ".",
  "actual": "在測試瀏覽器核對字段名稱與空值呈現",
  "recorded_at": "2026-01-01T00:03:00Z",
  "exit_code": null,
  "result": "passed",
  "evidence": "evidence/field-checklist.md#RUN-02"
}
```

passed 測試必須關聯同一 Task 中成功的觀測：command 為 exit_code=0、已執行且結果摘要未明示失敗，manual 為 result=passed、exit_code=null 且有證據。當摘要明示未執行、零項測試或失敗（例如 `Tests: 0, Assertions: 0.` 或 `FAIL`），或逐例 actual、evidence 與 passed 矛盾，不能據此判定通過。commands.actual 記錄命令或操作，不當作測試結論。合法 RED 與失敗歷史仍保留；GREEN 應引用真正成功的新觀測，不能只改測試標籤。Task 最後觀測及 cumulative_verification 各驗證項最後觀測使用同一成功規則，所以純人工／混合驗收也可如實完成。`ai_collaboration` 是唯一可選頂層欄位；kind/evidence 是上述觀測的條件式欄位，不放到 tests 或頂層。這些規則不證明觀測真實，也不授權將既定自動化驗收改成人工以掩蓋失敗；方式變更仍遵守原計畫核准邊界。

同一 Task、kind、workdir 及 planned_run_id 的重跑若失敗、略過或證據衝突，缺少本輪結果的舊通過情境須重新核實。保留歷史，取得同組對應情境的新通過紀錄後才恢復。其他目錄、其他驗證或尚未執行的命令不改寫該情境。將 not_run 的待執行命令與最後一次實測分列，保留逐例及累計驗證的失敗提示。沒有 planned_run_id 的 Task 命令各自獨立。

測試略過數與業務預期跳過下游步驟分開判斷。有略過項目的整組結果可佐證數量一致且有逐例證據的通過項。Task 的最後觀測或累計驗證任一組的最後觀測仍有略過時，不得標記完成。保留已核實的逐例結果和待驗範圍。

交接時明示當前 execution.json 的唯一寫入者與回收寫入責任的時點，不讓協調者與實作代理同時改寫同一檔案。委派回填時，brief 必須提供適用的完整欄位合同及可定位的 execution 範本，涵蓋 commands、tests 與 deviations 的欄位名、型別、ID／相對路徑格式及跨欄位關聯；只有空陣列或「回填結果」指示不足以構成輸出合同。驗證須對照既有 schema，不以只核對欄位名的自訂檢查冒充完整驗證。未委派寫入時，實作代理交回原始觀測及證據位置，由協調者依 schema 回填。`recorded_at` 表示實際記錄時刻；未即時採集的執行時間不得推算補造，須保留原始紀錄並明示缺口。修正 JSON 結構不代表補回缺失的歷史證據。

`completed` 必須同時具備開始／完成時間、已核對基線、所有 Task 的完成狀態、已執行命令、通過測試與證據、Task Diff review、成功的累計驗證及最終 Diff review；空陣列、null 時間或 not_run 不得支援完成宣稱。commit_policy 為 final-local-commit 時，完成狀態還必須有非 null 且格式正確的 final_commit_sha；none／task-local-commits 不得填 final_commit_sha。task-local-commits 下，每個 completed Task 必須有非 null 且格式正確的 commit_sha。RED 的預期失敗可保留為歷史命令，但完成 Task 的最後驗證須成功。publication schema 可檢查這些欄位關聯，無法證明填寫的觀測值真實。

execution 為 `not_started` 時可保留範本占位符，包含尚未最終化的草稿。其餘狀態已聲稱開始執行，manifest 必須有實際 approved_at／finalized_at、核准紀錄定位、明確的三項執行策略及全部正式文件／已列契約的非占位 SHA-256；execution 必須有實際包 ID、execution ID 與非占位 manifest_sha256，來源 revision 仍須符合已核對基線。manifest 狀態可為 approved；superseded 僅保留歷史紀錄的可讀性，不授權啟動或恢復已取代的執行。這是欄位一致性檢查，不計算實際 digest，也不代替外部收據核對。

`not_started` 不得與已觀測結果並存：execution 的所有 Task 也須未開始，base_commit_sha／final_commit_sha 為 null，final_diff_review 為 not_run，累積驗證只可為空或尚未執行的觀測。每個未開始 Task 的 changed_files 為空、commit_sha 為 null、diff_review 為 not_run，commands／tests 只可為空或 not_run；此規則也適用於 execution 已開始但尚未啟動的 Task。其餘觀測欄位仍遵守既有 null 規則，不能只改狀態標籤保留實際結果。workdir 只有在該觀測 not_run 時可保留範本占位符；已執行的自動化、人工及累積驗證均須填實際相對位置，倉庫根目錄使用 `.`。

execution 的 worktree 在未開始時可為 null、範本占位符或預定相對身份；開始後不論 current-checkout 或 isolated-worktree，均須填入實際相對身份，根目錄可用 `.`。此欄位檢查不證明真實隔離或恢復身份相符，仍須核對外部領用收據與實際工作區。

已填實的時間須符合 `approved_at ≤ finalized_at ≤ started_at ≤ finished_at`；逐對比較實際帶時區的時間點，允許相等，不按字串排序。未開始或尚未最終化的範本仍依上述狀態規則允許 null／占位符，不為比較補造時間。recorded_at 是實際記錄時刻，可晚於 finished_at；此時間鏈不限制如實補記的證據，也不證明外部核准真實。

commands、tests 與 cumulative_verification 依實際觀測順序追加，保留 RED、失敗與獲准重試，不排序或刪除歷史來通過完成門禁。Task 完成時，每個 test_id 的最後觀測須 passed；累積驗證按 `(kind, planned_run_id, workdir)` 分組，無 planned_run_id 時按 `(kind, actual, workdir)` 分組，省略 kind 時視為 command。每組最後觀測須符合上述成功規則。人工與自動化、不同驗證項或不同目錄的成功不能抵銷未解決的失敗；RUN ID 只標識觀測，不代表排序。此判定不授權重試或改命令，仍須遵守既有偏差／重新核准規則。

發布檢查只驗證公開範本的結構與欄位語義，不讀取 Git 忽略的真實需求包，也不證明外部核准、實際檔案雜湊或 worktree materialization 成功。執行者仍須完成上述實體驗證；本 Skill 不增加必要執行環境。

## 條件式接口契約

只有新增或變更接口時，依[接口契約與驗收](api-contract.md)處理。已有權威來源時只在 design 記錄精確引用、版本與變更；沒有來源才新增 `contracts/api.md` 與適用的請求／響應 Schema。沒有接口變更不生成空目錄。字段與結構由唯一 Schema 擁有；design、Task 和測試只引用並攜帶必要語義，不維護多份接口定義。

manifest v1 增加可選 `contract_files`，形式為包內路徑到 `{algorithm: "sha256", sha256: "實際64位小寫十六進位"}` 的物件；無文件時為 `{}`，既有不含此欄位的 v1 視為空。路徑限 `contracts/` 內 `.md`／`.json` 一般檔案，禁止穿越或符號連結。所有包內契約及本地 `$ref` 依賴必須列全，不能只登記 api.md 而漏 Schema。引用既有包外契約時使用其可驗證的版本及定位，不以額外副本冒充來源。

本節將上述四份 Markdown 身份流程擴展至已列出的包內契約：草擬、核准、最終化、worktree materialization、恢復與執行前驗證均包含 contract_files 的完整路徑集合與原始位元組 SHA。一次核准四份正式文件與所有已列契約及執行策略；文件集或契約內容變更須新包重新核准。不得先核准四份 Markdown 再追加未核准的接口文件。契約清單與其 digest 同時綁入包外核准紀錄及最終 manifest 收據。

materialization 的 allowlist 在四份 Markdown、manifest 及已核准 tasks 之外，增加已登記的 contract_files；其他文件仍不複製。來源與目標逐檔核驗；本地引用必須可解析，包外來源在目標中也必須版本一致且可讀。不能只複製四份 Markdown，讓執行者失去 Schema。缺漏、不同版本或 digest 不符時停止交接，不繞過驗證或修改 manifest 合理化差異。

Task brief 傳遞同一 operation、Schema 定位與影響該 Task 的精確值／副作用限制；保持既有 Global Constraints 的必要值摘錄與核准前對帳。接口驗收以真實實作證據為準，Mock／示例驗證只關閉對應的文檔檢查。實際結果寫入 execution.json；不改寫核准契約迎合錯誤實作。發布檢查僅驗證 contract_files 欄位形狀，不讀取真實包、不計算其檔案 SHA，也不證明 Schema 或外部 Mock 平台已驗證。

## 舊格式受限相容

讀取階段暫時接受既有 `docs/plans/YYYY-MM-DD-<topic>.md` 與 `docs/plans/YYYY-MM-DD-<topic>-test-design.md`，但先標記為 `legacy_flat`：

- 可作歷史意圖與證據索引，不因存在就視為已核准或可執行。
- 執行前仍需補成新計畫包並取得核准；不在讀取時自動轉換。
- 不自動移動、改名、覆蓋或刪除歷史計畫。
- 新生成、改版或重新核准的內容只寫入目錄式計畫包。

## 安全與 Provider bridge

計畫批准不擴張外部副作用。push、PR、merge、release、publish、部署、API mutation 與其他遠端寫入永遠保持獨立授權；安裝、setup、刪除與封存仍依 Provider 合同另行判定。API mutation 包含發送訊息與寫入外部資料，不因它被稱作測試就視為已授權。Provider 可讀 `implementation.md` 與 manifest 的中立欄位，但不能改寫正式產物所有權、繞過雜湊驗證或把 `execution.json` 當成第二份計畫。

### Superpowers 相容性矩陣

以下為可啟用條件，不是對所有版本的相容保證；選用時讀取本輪實際 Skill 的完整合同，將結果與版本或檔案 digest 記在 execution 的偏差／證據。能力不能滿足核准策略時不合格，改用已核准的相容執行者；切換 execution_mode 需重新核准。

| 合同面向 | executing-plans | subagent-driven-development |
| --- | --- | --- |
| 入口與 header | 直接讀 implementation.md，依核准模式啟用 | 同一入口；只在實際可用且已核准時使用子代理；不得只交付 Task 摘錄，brief 必須攜帶下述完整全域內容 |
| 工作區 | 要求 isolated-worktree 的版本不能配 current-checkout | 同左；先建工作區、完成 materialization，再建立 ledger |
| commit | 執行內容與收尾能力均須遵守 commit_policy | 預設逐 Task commit 的版本只接受 task-local-commits；none 或 final-local-commit 若不能遵守則不合格 |
| ledger／todos | 僅作操作索引，實際結果同步 execution | ledger 可保留 Provider 恢復索引；必須綁定完整 plan 路徑、包 ID 與 manifest SHA，不能只靠 implementation basename；同 workspace 衝突時停止 |
| 正式產物 | 不修改核准的 checkbox、狀態或步驟 | 同左；Provider brief 只是暫存摘錄，不自動成為 manifest 批准的 tasks |
| 偏差裁決 | 超出核准合同必須停止並重新核准 | 要求自行 ruling 的版本也必須接受 Global Constraints；無法遵守時不合格 |
| 收尾 | finishing 能力不能自動擴張 push、merge、publish 或刪除權限 | 清理 ledger 前須把完整 rulings、證據與恢復資訊寫入 execution 並核對；清理仍需既有授權 |

生成 implementation header 時只保留已核准的執行模式。`inline` 或 `provider` 不可保留 REQUIRED Superpowers 指令；Superpowers 模式僅指定已核准且通過矩陣的 Skill，不能讓執行者自行改選另一模式。同一執行槽只有一個所有者。

implementation 的 Global Constraints 必須自含會影響執行的精確值（介面/schema、限制、允許路徑、source revision、執行與 commit 策略），引用只用於溯源，不能取代值。這些是正式來源的機械摘錄，核准前逐字對帳。SDD 控制者建立每個 brief 時，須把完整 Global Constraints、execution policy、Spec 及必要依賴介面與 Task 原文一併交付，並在派送前核對；只會抽取 `### Task` 區塊且無法攜帶上下文的版本不合格，不能宣稱可直接兼容。

Provider 的 brief 提取結果須按 Markdown 標題層級核對邊界，不能只以「直到下一個 Task」判定結尾。最後一個 Task 後的 `Final cumulative verification` 等同級或更高層級章節仍由協調者擁有，不隨 Task 派發給實作代理。保留原始提取結果供查證；允許把目標 Task 與上述必要上下文機械組合為暫存 brief，並記錄來源位置及內容對帳。這不改寫正式計畫或新增 Task；無法可靠區分內容所有權時停止交接。

核准前以實際版本檢查整條執行與審查路徑。若只比較 BASE 與 HEAD 的工具看不到未提交修改，不能以空差異放行，也不得為工具補做 commit。若強制提交、自行改寫計畫、限制派工或必要能力包與策略不合，排除不相容選項並提出原生 inline。核准後改模式仍須重新核准。
