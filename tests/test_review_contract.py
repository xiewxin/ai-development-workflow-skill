from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "skills" / "ai-development-workflow"


class ReviewContractTest(unittest.TestCase):
    """驗證審查問題與計畫同步的公開合同。"""

    def read(self, relative: str) -> str:
        """讀取 Skill 內指定的 UTF-8 文件。"""
        return (SKILL_ROOT / relative).read_text(encoding="utf-8")

    def test_effective_ci_and_language_by_use(self) -> None:
        """工程複審須核對實際檢查來源與適用範圍。"""
        review = self.read("references/git-diff-review.md")
        for term in ("生效的 CI", "外部設定", "目標分支", "淨變更", "排除", "未驗證", "不觸發"):
            self.assertIn(term, review)
        self.assertIn("../SKILL.md#語言選擇規則", review)
        language = self.read("SKILL.md").split("## 語言選擇規則")[1].split("## ")[0]
        for term in ("相同用途", "使用者文案", "註解", "測試失敗提示", "日誌", "產生器"):
            self.assertIn(term, language)

    def test_query_performance_checks_share_one_contract(self) -> None:
        """規劃、實作與審查必須連到同一份可定位的查詢驗證規則。"""
        anchor = "本機查詢效能驗證"
        target = SKILL_ROOT / "references" / "test-design.md"
        for entry in ("SKILL.md", "references/requirement-plan.md", "references/git-diff-review.md"):
            with self.subTest(entry=entry):
                links = re.findall(r"\]\(([^)#]+)#" + anchor + r"\)", self.read(entry))
                self.assertEqual([(SKILL_ROOT / entry).parent / link for link in links], [target])
        self.assertEqual(target.read_text(encoding="utf-8").splitlines().count("## " + anchor), 1)

    def test_review_uses_stable_ids_and_three_severities(self) -> None:
        """審查問題應使用穩定編號、三檔嚴重度與完整狀態。"""
        review = self.read("references/git-diff-review.md")
        for expected in (
            "## 嚴重度",
            "## Finding 合同",
            "## 問題狀態",
            "## 複審輸出",
            "REV-001",
            "高",
            "中",
            "低",
            "緊急",
            "待處理",
            "已修正待驗證",
            "已關閉",
            "接受風險",
        ):
            self.assertIn(expected, review)
        for legacy in ("**P0**", "**P1**", "**P2**", "**P3**"):
            self.assertNotIn(legacy, review)

    def test_test_priority_remains_p0_to_p3(self) -> None:
        """測試情境仍應保留風險導向的 P0 至 P3 排序。"""
        test_design = self.read("references/test-design.md")
        for priority in ("P0", "P1", "P2", "P3"):
            self.assertIn(priority, test_design)

    def test_review_uses_two_independent_evidence_axes_and_one_rev_list(self) -> None:
        """需求符合度與工程品質應獨立取證，再去重成單一清單。"""
        skill = self.read("SKILL.md")
        review = self.read("references/git-diff-review.md")
        for expected in ("Spec／範圍", "Standards／工程品質"):
            self.assertIn(expected, skill)
            self.assertIn(expected, review)
        for expected in (
            "## 雙軸獨立取證",
            "先各自形成候選證據",
            "預設派發兩個獨立 Reviewer",
            "單一 `REV-*` 清單",
            "同一根因同時被兩軸發現時合併一項",
            "任一軸沒有 finding 不是跳過另一軸的理由",
        ):
            self.assertIn(expected, review)
        scenarios = (ROOT / "tests" / "scenarios.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("情境二十六：雙軸審查發現重疊與獨立問題", scenarios)
        self.assertIn("兩軸循序執行即可", scenarios)
        self.assertIn("不保留兩套問題編號", scenarios)

    def test_plan_change_sync_is_explicit(self) -> None:
        """計畫應區分事實更正、候選變更與已核准偏差。"""
        guide = self.read("references/requirement-plan.md")
        template = self.read("assets/requirement-plan-template.md")
        for expected in ("待核准候選變更", "事實更正", "已核准偏差", "退回草擬"):
            self.assertIn(expected, guide)
        self.assertIn("## 變更紀錄", template)
        for expected in ("候選", "核准證據", "同步結果"):
            self.assertIn(expected, template)

    def test_cross_repository_rereview_keeps_independent_findings(self) -> None:
        """跨倉庫修正邊界不同時應獨立編號與複審。"""
        review = self.read("references/git-diff-review.md")
        scenarios = (ROOT / "tests" / "scenarios.md").read_text(encoding="utf-8")
        for expected in (
            "跨倉庫、跨合同或需獨立修正／驗證／接受風險時分開編號",
            "使用者直接引用 `REV-*` 時",
            "明示關聯項",
            "複審仍需重新盤點完整",
        ):
            self.assertIn(expected, review)
        self.assertIn("`REV-002` 尚未修正時保持「待處理」", scenarios)
        self.assertIn("不因關聯項關閉而自動關閉", scenarios)

    def test_candidate_change_stops_affected_implementation(self) -> None:
        """超出核准範圍時應退回草擬並停止受影響實作。"""
        guide = self.read("references/requirement-plan.md")
        self.assertIn("計畫狀態退回草擬", guide)
        self.assertIn("停止受影響實作", guide)
        self.assertIn("不得先污染正式章節", guide)

    def test_review_assignment_and_fallback(self) -> None:
        review = self.read("references/git-diff-review.md")
        axes = review.split("## 雙軸獨立取證", 1)[1].split("\n## ", 1)[0]
        for rule in ("全新上下文", "唯讀並行", "同一版本", "主代理自審",
                     "不自動增加第三人", "循序派發", "不得宣稱完成雙人獨立審查"):
            with self.subTest(rule=rule):
                self.assertIn(rule, axes)
        self.assertNotIn("不要求子代理", axes)
        for rule in ("兩軸共用的准入條件", "明確依據", "本次範圍", "實際影響",
                     "具體證據", "核對反證", "行動方向", "不得在第一項停止",
                     "允許零項", "本次應做卻遺漏", "待確認", "覆蓋限制"):
            with self.subTest(admission=rule):
                self.assertIn(rule, axes)
        self.assertIn("依審查指南派發", self.read("SKILL.md"))
        scenarios = (ROOT / "tests/scenarios.md").read_text(encoding="utf-8")
        self.assertIn("V1 分工與降級", scenarios)

    def test_review_decisions_and_budget(self) -> None:
        review = self.read("references/git-diff-review.md")
        for heading, rules in (
            ("多來源審查", ("拒絕理由", "低等級不自動修復", "最小充分修復")),
            ("修復後驗證", ("一次集中修復", "兩個全新", "完整 Diff",
                           "不自動進入第三輪", "不得宣稱通過")),
            ("複審輸出", ("首輪遺漏", "修復引入", "資訊變化", "原因未明", "簡短摘要")),
        ):
            section = review.split("## " + heading, 1)[1].split("\n## ", 1)[0]
            for rule in rules:
                with self.subTest(heading=heading, rule=rule):
                    self.assertIn(rule, section)
        summary = review.split("## 複審輸出", 1)[1].split("\n## ", 1)[0]
        for legacy in ("過度設計建議的排除數", "人工介入次數"):
            self.assertNotIn(legacy, summary)
        output = review.split("## 輸出順序", 1)[1].split("\n## ", 1)[0]
        self.assertIn("未發現需要修正的明確問題", output)
        self.assertIn("關鍵驗收未驗", output)
        self.assertIn("首行只給一次簡短結論", output)
        self.assertIn("問題（高至低）→ 待確認事項 → 驗證限制與剩餘風險", output)
        self.assertNotIn("背景偏差 → 簡短總結", output)
        self.assertIn("不重複總結", output)
        for path, rule in (("README.md", "一次集中修復"),
                           ("README.en.md", "one batch of fixes"),
                           ("tests/scenarios.md", "V1 修復與停止")):
            with self.subTest(path=path):
                self.assertIn(rule, (ROOT / path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
