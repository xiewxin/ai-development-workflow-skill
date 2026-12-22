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
            "不要求子代理",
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


if __name__ == "__main__":
    unittest.main()
