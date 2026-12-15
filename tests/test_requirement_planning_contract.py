from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "skills" / "ai-development-workflow"


class RequirementPlanningContractTest(unittest.TestCase):
    """驗證需求計畫的適應性細化與可執行切片合同。"""

    def read(self, relative: str) -> str:
        """讀取 Skill 內指定的 UTF-8 文件。"""
        return (SKILL_ROOT / relative).read_text(encoding="utf-8")

    def test_new_plan_retains_traceable_sources_for_handoff(self) -> None:
        delivery = self.read("assets/delivery-template.md")
        for field in ("需求來源", "任務系統", "原型", "關聯文件", "補充確認", "差異"):
            self.assertIn(field, delivery.split("## 目標與驗收")[0])
        self.assertIn("./delivery.md", self.read("assets/test-design-template.md"))
        guide = self.read("references/requirement-plan.md")
        for term in ("delivery.md", "頁面", "敏感參數", "僅有對話", "不回填"):
            self.assertIn(term, guide)

    def test_clarification_resolves_facts_before_asking_decisions(self) -> None:
        """可查事實應自行探索，必要決策才逐題確認。"""
        guide = self.read("references/requirement-plan.md")
        for expected in (
            "可由環境查證的事實",
            "一次只問一個問題",
            "建議答案",
            "不重複提問",
        ):
            self.assertIn(expected, guide)

    def test_existing_domain_context_and_adrs_are_read_conditionally(self) -> None:
        """既有領域脈絡與決策應按需驗證，缺少時不製造文件。"""
        skill = self.read("SKILL.md")
        guide = self.read("references/requirement-plan.md")
        for content in (skill, guide):
            for expected in ("CONTEXT.md", "CONTEXT-MAP.md", "ADR"):
                self.assertIn(expected, content)
        self.assertIn("不存在時不建立", skill)
        self.assertIn("不存在時不建立", guide)
        self.assertIn("不新增必填章節", guide)
        self.assertIn("目前程式碼", guide)
        scenarios = (ROOT / "tests" / "scenarios.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("情境二十五：領域決策與目前需求衝突", scenarios)
        self.assertIn("不自動建立新的 CONTEXT、ADR", scenarios)

    def test_plan_template_uses_adaptive_behavior_scenarios(self) -> None:
        """只有適用時才展開使用者可觀察行為。"""
        skill = self.read("SKILL.md")
        guide = self.read("references/requirement-plan.md")
        template = self.read("assets/requirement-plan-template.md")
        self.assertIn("可觀察行為場景", skill)
        self.assertIn("適應性細化", guide)
        self.assertIn("行為與驗收場景（僅適用時保留）", template)
        self.assertIn("不強制產生冗長 User Stories", guide)

    def test_plan_selects_a_high_stable_test_seam(self) -> None:
        """計畫需以使用者可觀察的最高穩定公開介面為測試 seam。"""
        skill = self.read("SKILL.md")
        guide = self.read("references/requirement-plan.md")
        template = self.read("assets/requirement-plan-template.md")
        for content in (skill, guide, template):
            self.assertIn("測試 seam", content)
            self.assertIn("使用者可觀察", content)
        self.assertIn("現成低層測試不能充分驗證可見合同", guide)

    def test_implementation_uses_vertical_slices_and_blocking_edges(self) -> None:
        """實作切片應表達端到端成果、阻塞關係與完成判準。"""
        guide = self.read("references/requirement-plan.md")
        template = self.read("assets/requirement-plan-template.md")
        for expected in (
            "## 實作切片",
            "端到端可驗證成果",
            "Blocked by",
            "完成判準",
        ):
            self.assertIn(expected, template)
        self.assertIn("垂直切片", guide)
        self.assertIn("阻塞關係", guide)

    def test_wide_refactor_uses_expand_migrate_contract(self) -> None:
        """無法垂直切分的廣泛機械變更應維持可回歸遷移。"""
        guide = self.read("references/requirement-plan.md")
        for expected in (
            "Wide refactor",
            "expand → migrate → contract",
            "整合關卡",
        ):
            self.assertIn(expected, guide)


if __name__ == "__main__":
    unittest.main()
