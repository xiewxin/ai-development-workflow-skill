from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class PersonalWorkflowContractTest(unittest.TestCase):
    """檢查個人開發流程的責任章節與關鍵規則。"""

    def check_section(self, path, heading, phrases, *, forbidden=()):
        """只在指定章節及子章節核對規則。"""
        text = (ROOT / path).read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertEqual(lines.count(heading), 1, heading)
        start = lines.index(heading) + 1
        depth = len(heading.split()[0])
        boundary = re.compile(r"^#{1,%d} " % depth)
        end = next((n for n in range(start, len(lines))
                    if boundary.match(lines[n])), len(lines))
        section = "\n".join(lines[start:end])
        for phrase in phrases:
            with self.subTest(path=path, phrase=phrase):
                self.assertIn(phrase, section)
        for phrase in forbidden:
            with self.subTest(path=path, forbidden=phrase):
                self.assertNotIn(phrase, section)

    def test_slice_01(self):
        """限制計畫偏差，保留人工複審。"""
        self.check_section(
            "skills/ai-development-workflow/references/plan-package.md",
            "## execution.json 回填",
            ["每個變更區塊", "同檔其他業務邏輯", "只有已核准的替代 RUN"],
        )
        self.check_section(
            "skills/ai-development-workflow/references/plan-package.md",
            "### Superpowers 相容性矩陣",
            ["不能以空差異放行", "核准後改模式"],
        )
        self.check_section(
            "skills/ai-development-workflow/references/git-diff-review.md",
            "## 複審輸出",
            ["原基線重查", "複審本身不授權"],
        )

    def test_slice_02(self):
        """簡化小型修復並支援單一需求恢復。"""
        self.check_section(
            "skills/ai-development-workflow/references/requirement-plan.md",
            "## 文件密度檔位",
            ["故障已重現", "完整流程仍保留六檔", "高頻查詢"],
        )
        self.check_section(
            "skills/ai-development-workflow/references/plan-package.md",
            "## 計畫身份與核准",
            ["只讀指定計畫", "下一個可做步驟", "不重設進度"],
        )

    def test_slice_03(self):
        """按依賴與資源判斷並行資格。"""
        self.check_section(
            "skills/ai-development-workflow/references/requirement-plan.md",
            "## 實作切片與 Wide refactor",
            ["雙向讀寫衝突", "檔案不同仍須檢查", "協調者去重"],
        )
        self.check_section(
            "skills/ai-development-workflow/references/plan-package.md",
            "## 條件式 tasks/",
            [
                "派生 Task 不授予額外寫入權", "一個實作寫入者", "隔離 worktree",
                "預設由協調者回填", "明確委派", "唯一寫入者及交還時點",
                "委派期間僅該代理可寫入", "交還後由協調者接手",
            ],
            forbidden=("協調者統一回填證據",),
        )

    def test_slice_04(self):
        """檢查知識更新並同步使用說明。"""
        self.check_section(
            "skills/ai-development-workflow/references/requirement-plan.md",
            "## 文件改動",
            [
                "規劃時查閱", "完整差異審查前", "沿用本節的文件改動判定規則",
                "僅在入口或查找方式改變時同步索引", "必要文件未獲核准",
            ],
            forbidden=("沿用下方二選一", "沿用上方二選一"),
        )
        self.check_section(
            "skills/ai-development-workflow/references/skill-orchestration.md",
            "## 能力執行生命週期",
            ["選配能力缺席時由原生流程核對", "文件工具不擴張寫入範圍"],
        )
        self.check_section(
            "skills/ai-development-workflow/SKILL.md",
            "## 文件與程式碼確認點",
            ["切片依賴", "檢查知識更新"],
        )
        self.check_section(
            "README.md",
            "## 完整流程",
            ["同一計畫的實作依序進行", "複審不會自動提交"],
        )
        self.check_section(
            "README.en.md",
            "## Full Workflow",
            ["Implementation within one plan stays sequential", "A second review does not commit changes"],
        )
