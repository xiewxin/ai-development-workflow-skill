"""Exercise execution identity, command/test consistency and manual evidence."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/ai-development-workflow"
BASH_EXECUTABLE = shutil.which("bash") or "bash"


class ExecutionObservationTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.skill = Path(self.temporary.name).resolve() / "skill"
        shutil.copytree(SKILL, self.skill, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        self.manifest = json.loads((SKILL / "assets/manifest-template.json").read_text())
        self.manifest.update(plan_package_id="observation-plan", execution_id="observation-execution",
                             source_revision="a" * 40, status="approved", approved_at="2026-01-01T00:00:00Z",
                             finalized_at="2026-01-01T00:01:00Z", approval_record="test-conversation",
                             execution_mode="inline", worktree_policy="isolated-worktree", commit_policy="none")
        for metadata in self.manifest["files"].values():
            metadata["sha256"] = "b" * 64
        self.execution = json.loads((SKILL / "assets/execution-template.json").read_text())
        self.execution.update(plan_package_id="observation-plan", execution_id="observation-execution",
                              manifest_sha256="c" * 64, base_commit_sha="a" * 40, status="completed",
                              started_at="2026-01-01T00:02:00Z", finished_at="2026-01-01T00:04:00Z",
                              worktree="worktrees/example", final_diff_review="passed")
        self.command = dict(run_id="RUN-01", planned_run_id="RUN-01", workdir=".", actual="test-command",
                            recorded_at="2026-01-01T00:03:00Z", exit_code=0, result="passed")
        self.test = dict(test_id="T-01", run_id="RUN-01", actual="test-command",
                         recorded_at=self.command["recorded_at"], evidence="test-output", status="passed")
        self.execution["tasks"][0].update(status="completed", changed_files=["src/example.py"],
                                          diff_review="passed", commands=[self.command], tests=[self.test])
        self.execution["cumulative_verification"] = [{**self.command, "run_id": "RUN-03"}]


    def test_actual_execution_identifiers(self):
        for value, ok in (("RUN-01", True), ("QA-FINAL", True), ("REV012-SUITE-REPEAT", True),
                          ("A"*64, True), ("RUN-X", False), ("RUN-1", False),
                          ("QA--T", False), ("qa", False), ("A"*65, False)):
            with self.subTest(value=value):
                self.command["run_id"] = self.test["run_id"] = value
                self.validate(self.execution, ok)
                self.command["run_id"] = self.test["run_id"] = "RUN-01"
                final = self.execution["cumulative_verification"][0]
                final["run_id"] = value if value != "RUN-01" else "RUN-03"
                self.validate(self.execution, ok)
                final["run_id"] = "RUN-03"
        self.command["planned_run_id"] = "QA-FINAL"
        self.validate(self.execution, False)

    def test_real_package_cli(self):
        from hashlib import sha256
        import sys
        root = self.skill.parent / "plan"
        root.mkdir()
        script = self.skill / "scripts/validate_execution.py"
        self.assertTrue(script.is_file(), "missing read-only CLI")
        table = "# Cases\n\n## 交付測試清單\n\n| 情境 ID | 驗證類型 | 執行 ID／方式 | 交付阻斷標準 | Task ID |\n| --- | --- | --- | --- | --- |\n"
        first = "| T-01 | 自動化 | RUN-01 | 必要 | S-01 |\n"
        second = "| T-02 | 自動化 | RUN-02 | 必要 | S-02 |\n"
        self.test["evidence"] = "report#RUN-01/T-01"
        base = copy.deepcopy(self.execution)
        final = base["cumulative_verification"][0]
        final["planned_run_id"] = "RUN-03"

        def check(code, data=base, design=table+first, args=(), bad="", file=False, contains=(),
                  pipe="utf-8", absent=(), manifest_fields=None):
            with self.subTest(code=code, bad=bad, args=args, index=check.count):
                check.count += 1
                def write(name, raw):
                    (root/name).write_bytes(raw)
                    return sha256(raw).hexdigest()
                for name, meta in self.manifest["files"].items():
                    meta["sha256"] = write(name, (design if name=="test-design.md" else name).encode())
                manifest = dict(self.manifest, **(manifest_fields or {}))
                digest = write("manifest.json", json.dumps(manifest).encode())
                write("execution.json", json.dumps(dict(data, manifest_sha256=digest)).encode())
                if bad == "key":
                    write("execution.json", b'{"private":1,"private":2}')
                if bad == "syntax":
                    write("execution.json", b'{"private":')
                if bad in ("design.md", "manifest.json"):
                    with (root/bad).open("ab") as stream:
                        stream.write(b" ")
                if bad == "link":
                    (root/"design.md").unlink()
                    (root/"design.md").symlink_to(root/"delivery.md")
                def snapshot():
                    return {p.name: p.read_bytes() for p in root.iterdir()}
                before = snapshot()
                result = subprocess.run([sys.executable, "-B", str(script),
                                         str(root/"execution.json" if file else root), *args],
                                        capture_output=True, encoding="utf-8",
                                        env=dict(os.environ, PYTHONIOENCODING=pipe))
                self.assertEqual(before, snapshot())
                self.assertEqual(result.returncode, code, result.stdout+result.stderr)
                self.assertTrue(result.stdout.startswith(("OK","INVALID","INCOMPLETE")[code]))
                self.assertNotIn("Traceback", result.stderr)
                for fragment in contains:
                    self.assertIn(fragment, result.stdout)
                for fragment in absent:
                    self.assertNotIn(fragment, result.stdout)
                self.assertNotIn("private", result.stdout+result.stderr)
        check.count = 0
        # REV-006: localize the failing field, never a valid sibling or raw value.
        for field, sibling in (("actual", "evidence"), ("evidence", "actual")):
            for value in ("FAIL", ""):
                data = copy.deepcopy(base)
                data["tasks"][0]["tests"][0][field] = value
                check(1, data, contains=(f"tasks[0].tests[0].{field}",),
                      absent=(f"tests[0].{sibling}",))
        data = copy.deepcopy(base)
        data["tasks"][0]["tests"][0].update(actual="FAIL", evidence="FAIL")
        check(1, data, contains=("tests[0].actual", "tests[0].evidence"))
        for field, value in (("schema_version", 2), ("execution_id", "private"),
                             ("plan_package_id", "private"), ("base_commit_sha", "d"*40),
                             ("worktree", "/private"), ("final_commit_sha", "e"*40),
                             ("finished_at", None), ("final_diff_review", "failed")):
            check(1, dict(base, **{field: value}), contains=("execution.json", field))
        for field, value in (("schema_version", 2), ("source_revision", "private"),
                             ("commit_policy", "private"), ("approved_at", None)):
            check(1, manifest_fields={field: value}, contains=("manifest.json", field))
        check(1, manifest_fields={"approved_at": "2026-01-01T00:01:30Z"},
              contains=("approved_at", "finalized_at"))
        check(1, manifest_fields={"contract_files": {"contracts/private.md":
                  {"algorithm": "sha256", "sha256": "private"}}},
              contains=("contract_files[0].sha256",))
        check(1, manifest_fields={"derived_tasks": [{}]}, contains=("derived_tasks[0]", "task_id"))
        for field, value in (("commit_sha", "d"*40), ("diff_review", "failed"),
                             ("changed_files", ["/private"])):
            data = copy.deepcopy(base)
            data["tasks"][0][field] = value
            check(1, data, contains=(f"tasks[0].{field}",))
        for collection in ("commands", "cumulative_verification"):
            path = ("tasks[0]." if collection == "commands" else "") + collection + "[0]."
            for field, value in (("actual", None), ("recorded_at", None), ("workdir", "/private"),
                                 ("exit_code", None), ("exit_code", 1), ("result", "FAIL")):
                data = copy.deepcopy(base)
                parent = data["tasks"][0] if collection == "commands" else data
                parent[collection][0][field] = value
                check(1, data, contains=(path+field,))
            data = copy.deepcopy(base)
            parent = data["tasks"][0] if collection == "commands" else data
            parent[collection][0].update(kind="manual", exit_code=None, evidence="FAIL")
            check(1, data, contains=(path+"evidence",), absent=(path+"exit_code",))
        deviation = dict(task_id="S-01", original_step="a", new_fact="b", impact="c",
                         requires_reapproval=False, resolution="d")
        check(1, dict(base, deviations=[deviation, dict(deviation, impact="")]),
              contains=("deviations[1].impact",), absent=("deviations[0]",))
        check(1, dict(base, remaining_risks=["ok", ""]), contains=("remaining_risks[1]",))
        check(1, dict(base, ai_collaboration=[""]), contains=("ai_collaboration[0]",))
        # A manual observation needs a source as well as its run suffix.
        manual = copy.deepcopy(base)
        record = manual["tasks"][0]["commands"][0]
        record.update(kind="manual", exit_code=None, evidence="checklist#RUN-01")
        manual_plan = table + first.replace("自動化", "手動")
        check(0, manual, manual_plan)
        record.update(evidence="#RUN-01")
        check(2, manual, manual_plan)
        # Count checks must use the same grammar as the status check.
        counts = copy.deepcopy(base)
        counts["tasks"][0]["commands"][0]["result"] = "2 passed, 00 failed, 00 skipped"
        check(2, counts)
        check(2, design=table + first + first)
        check(2, design="# Old\n\n## 歷史\n\n" + table + first)
        check(2, design=table + first + "\n## 交付測試清單\n")
        check(2, design=table + first + "| T-02 | 自動化 | RUN-01 | 必要 | S-01 |\n")
        for field, value in (("planned_run_id", None), ("run_id", "RUN-03")):
            data = copy.deepcopy(base)
            data["tasks"][0]["commands"][0][field] = value
            check(1, data)
        delayed = copy.deepcopy(base)
        delayed["tasks"][0]["tests"][0]["recorded_at"] = "2026-01-02T00:00:00Z"
        check(0, delayed)
        # A locator is structured data: run names and paths are not runner output.
        for rid in ("QA-1FAILED", "QA-1ERROR"):
            for manual_mode in (False, True):
                data = copy.deepcopy(base)
                task = data["tasks"][0]
                task["commands"][0].update(run_id=rid)
                task["tests"][0].update(run_id=rid, evidence=f"report#{rid}/T-01")
                if manual_mode:
                    task["commands"][0].update(kind="manual", exit_code=None, evidence=f"report#{rid}")
                    data["cumulative_verification"][0].update(
                        kind="manual", run_id=rid+"-ALL", exit_code=None, evidence=f"report#{rid}-ALL")
                check(0, data, manual_plan if manual_mode else table+first)
        for source in ("/report", "/", "../report", ".", "a/../b", "a//b"):
            data = copy.deepcopy(base)
            data["tasks"][0]["tests"][0]["evidence"] = source + "#RUN-01/T-01"
            check(2, data)
        data = copy.deepcopy(base)
        data["tasks"][0]["tests"][0]["test_id"] = "T-0"
        check(1, data, contains=(".tests[0].test_id",))
        # No plan ID: Task operations are independent. Cumulative retries use actual.
        for cumulative in (False, True):
            data = copy.deepcopy(base)
            records = data["cumulative_verification"] if cumulative else data["tasks"][0]["commands"]
            op = dict(self.command, planned_run_id=None, actual="operation")
            records[:0] = [dict(op, run_id="OP-A", result="failed", exit_code=1),
                           dict(op, run_id="OP-B")]
            check(0 if cumulative else 2, data)
            data.update(status="in_progress", finished_at=None)
            if not cumulative:
                data["tasks"][0].update(status="in_progress", diff_review="not_run")
            for kind in ("command", "manual"):
                records[:] = [dict(self.command, run_id="RED", result="failed", exit_code=1),
                              dict(self.command, run_id="WAIT", kind=kind, result="not_run",
                                   actual=None, recorded_at=None, exit_code=None)]
                if not cumulative:
                    data["tasks"][0]["tests"] = []
                else:
                    for r in records:
                        r["planned_run_id"] = "RUN-03"
                check(2, data, contains=("RED", "WAIT"))
                if kind == "manual":
                    records[-1]["evidence"] = None
                    check(2, data, contains=("RED", "WAIT"))
        # The complete three-counter format has one numeric interpretation.
        for failed, skipped, code in (("01", "0", 1), ("0", "01", 1), ("00", "00", 0)):
            summary = f"1 passed, {failed} failed, {skipped} skipped"
            for where in ("history", "task", "cumulative"):
                data = copy.deepcopy(base)
                task = data["tasks"][0]
                if where == "history":
                    task["commands"].insert(0, dict(self.command, run_id="OLD", result=summary))
                    task["tests"].insert(0, dict(self.test, run_id="OLD", evidence="report#OLD/T-01"))
                elif where == "task":
                    task["commands"][0]["result"] = summary
                else:
                    data["cumulative_verification"][0]["result"] = summary
                check(code, data)
        for collection in ("commands", "tests", "cumulative_verification"):
            data = copy.deepcopy(base)
            parent = data if collection == "cumulative_verification" else data["tasks"][0]
            del parent[collection][0]["recorded_at"]
            check(1, data, contains=(collection+"[0]", "recorded_at"))
        data = copy.deepcopy(base)
        data["tasks"][0]["tests"][0]["run_id"] = "RUN-03"
        check(1, data, contains=("tests[0].run_id",), pipe="cp1252")
        check(0, file=True)
        for bad in ("key","syntax","design.md","manifest.json"):
            check(1, bad=bad)
        check(1, dict(base,tasks=[None]))
        check(2, design="old layout")
        check(2, design=table+first+second)
        check(1, design=table+first.replace("RUN-01","RUN-09"), contains=("commands[0].planned_run_id",))
        check(1, design=table+first.replace("自動化","手動"), contains=("commands[0].kind",))
        for result, code in (("passed",0), ("1 passed, 0 failed, 0 skipped",0),
                             ("FAILED",1), ("0 passed, 0 failed",1),
                             ("1 passed, 1 skipped",1), ("unspecified output",2)):
            for cumulative in (True,False):
                data = copy.deepcopy(base)
                (data["cumulative_verification"] if cumulative else data["tasks"][0]["commands"])[0]["result"] = result
                check(code, data)
        data = copy.deepcopy(base)
        data["tasks"][0]["commands"][0]["result"] = "2 passed, 0 failed, 0 skipped"
        check(2,data)
        for key, value, code in (("evidence","1 passed",2),("run_id","RUN-03",1)):
            data = copy.deepcopy(base)
            data["tasks"][0]["tests"][0][key] = value
            check(code, data)
        data = copy.deepcopy(base)
        item = data["tasks"][0]
        item["tests"].append(dict(self.test))
        check(1, data)
        item["tests"].pop()
        item["commands"].insert(0,dict(self.command,run_id="RED",result="failed",exit_code=1))
        item["tests"].insert(0,dict(self.test,run_id="RED",status="failed",evidence="red report"))
        check(0, data)
        item["commands"][0]["workdir"] = "other"
        check(2, data)
        data = copy.deepcopy(base)
        data["tasks"].append(dict(data["tasks"][0], task_id="S-02",
            commands=[dict(self.command, run_id="QA-FINAL", planned_run_id="RUN-02")],
            tests=[dict(self.test, test_id="T-02", run_id="QA-FINAL", evidence="report#QA-FINAL/T-02")]))
        check(0,data,table+first+second)
        data["tasks"][1]["tests"][0]["run_id"]="RUN-01"
        check(1,data,table+first+second)
        data["tasks"][1].update(status="not_started",commands=[],tests=[],changed_files=[],diff_review="not_run")
        data.update(status="in_progress",finished_at=None,final_diff_review="not_run",cumulative_verification=[])
        check(2,data,table+first+second)
        for stage in ("repair","task"):
            check(0,data,table+first+second,("--stage",stage,"--task","S-01"))
        data["deviations"]=[dict(task_id="S-99",original_step="check",new_fact="change",
                                 impact="none",requires_reapproval=False,resolution="recorded")]
        check(1,data)
        if sys.platform != "win32":
            check(1,bad="link")

    def validate(self, execution, accepted, error_kind="execution"):
        for name, value in (("manifest", self.manifest), ("execution", execution)):
            (self.skill / f"assets/{name}-template.json").write_text(json.dumps(value))
        result = subprocess.run([BASH_EXECUTABLE, str(ROOT / "scripts/validate-publication.sh"), str(self.skill)],
                                capture_output=True, encoding="utf-8", check=False)
        self.assertEqual(result.returncode, 0 if accepted else 1, result.stdout + result.stderr)
        if not accepted:
            self.assertIn(f"[{error_kind} 欄位]", result.stdout)

    def test_case_suffix_is_not_a_run_or_task_suffix(self):
        for cid, ok in (("T-08a", True), ("T-123AB", True), ("T-1", False),
                        ("T-01.1", False), ("T-01a2", False)):
            with self.subTest(cid=cid):
                self.test["test_id"] = cid
                self.validate(self.execution, ok)
        self.test["test_id"] = "T-01"
        for record, key in ((self.command, "planned_run_id"), (self.command, "run_id"),
                            (self.execution["tasks"][0], "task_id")):
            original = record[key]
            record[key] += "a"
            self.validate(self.execution, False)
            record[key] = original

    def test_shared_handoff_summaries(self):
        samples = json.loads((ROOT / "tests/fixtures/handoff.json").read_text(encoding="utf-8"))
        for sample in samples["summaries"] + samples["counted_skips"]:
            with self.subTest(result=sample["result"]):
                self.command["result"] = sample["result"]
                self.validate(self.execution, sample["accepted"])

    def test_zero_exit_does_not_override_explicit_failure(self):
        for record in (self.command, self.execution["cumulative_verification"][0]):
            for summary in ("FAILED", "失敗", "failed: 1", "2 failed", "1 個失敗", "FAILURES!"):
                with self.subTest(summary=summary, run=record["run_id"]):
                    record["result"] = summary
                    self.validate(self.execution, False)
            record["result"] = "5 passed, 0 failed, Errors: 0"
            self.validate(self.execution, True)

    def test_contradictory_test_results_and_empty_suites(self):
        for record, field, value in (
            (self.test, "actual", "FAILED"), (self.test, "evidence", "1 failed"),
            (self.command, "result", "No tests executed!"),
            (self.execution["cumulative_verification"][0], "result", "no tests ran in 0.01s"),
            (self.command, "result", "0 passed, 0 failed"),
        ):
            with self.subTest(field=field, value=value):
                old = record[field]
                record[field] = value
                try:
                    self.validate(self.execution, False)
                finally:
                    record[field] = old
        self.test["actual"] = "預期失敗，實際符合預期"
        self.validate(self.execution, True)
        manual = self.manual_execution()
        manual["cumulative_verification"][0]["evidence"] = "未執行"
        self.validate(manual, False)

    def test_skipped_cumulative_or_last_command_cannot_complete(self):
        for records in (self.execution["cumulative_verification"], self.execution["tasks"][0]["commands"]):
            with self.subTest(run=records[0]["run_id"]):
                records.append({**self.command, "run_id": "RUN-04", "result": "1 passed, 1 skipped"})
                self.validate(self.execution, False)
                records.pop()
                self.validate(self.execution, True)

    def test_failed_retry_without_case_cannot_be_resolved_by_lint(self):
        commands = self.execution["tasks"][0]["commands"]
        commands.extend([
            {**self.command, "run_id": "RUN-04", "result": "1 skipped"},
            {**self.command, "run_id": "RUN-05", "actual": "lint", "planned_run_id": None},
        ])
        self.validate(self.execution, False)
        commands[1]["workdir"] = "other"
        self.validate(self.execution, True)
        commands[1]["workdir"] = "."
        commands.append({**self.command, "run_id": "RUN-06"})
        self.execution["tasks"][0]["tests"].append({**self.test, "run_id": "RUN-06"})
        self.validate(self.execution, True)

    def test_mixed_summary_requires_matching_case_states(self):
        self.execution.update(status="in_progress", finished_at=None, final_diff_review="not_run")
        task = self.execution["tasks"][0]
        task.update(status="in_progress", diff_review="not_run")
        second = {**self.test, "test_id": "T-02"}
        task["tests"].append(second)
        self.command["result"] = "1 passed, 1 skipped"
        self.validate(self.execution, False)
        second["status"] = "skipped"
        self.validate(self.execution, True)
        self.command["result"] = "Skipped: 2"
        self.validate(self.execution, False)
        self.command["result"] = "2 passed, 1 skipped"
        self.validate(self.execution, False)
        task["tests"].append({**self.test, "test_id": "T-03"})
        self.validate(self.execution, True)

    def test_passed_test_requires_its_own_successful_command(self):
        self.validate(self.execution, True)
        failed = copy.deepcopy(self.execution)
        failed["tasks"][0]["commands"] = [
            {**self.command, "exit_code": 1, "result": "expected RED"},
            {**self.command, "run_id": "RUN-02", "planned_run_id": None, "actual": "git status"},
        ]
        self.validate(failed, False)
        # Keep legitimate RED history and bind the passed test to actual GREEN.
        retry = copy.deepcopy(failed)
        retry["tasks"][0]["commands"][1].update(actual="test-command", planned_run_id="RUN-01")
        retry["tasks"][0]["tests"][0]["run_id"] = "RUN-02"
        self.validate(retry, True)

    def test_passed_test_cannot_borrow_another_tasks_command(self):
        second = copy.deepcopy(self.execution["tasks"][0])
        second.update(task_id="S-02", commands=[{**self.command, "run_id": "RUN-02"}])
        self.execution["tasks"].append(second)  # T-01 still points to S-01's RUN-01.
        self.validate(self.execution, False)

    def manual_execution(self):
        manual = copy.deepcopy(self.execution)
        observation = {**self.command, "kind": "manual", "actual": "Inspect field labels in browser",
                       "exit_code": None, "result": "passed", "evidence": "evidence/field-labels.png"}
        manual["tasks"][0]["commands"] = [observation]
        manual["tasks"][0]["tests"][0].update(actual=observation["actual"], evidence=observation["evidence"])
        manual["cumulative_verification"] = [{**observation, "run_id": "RUN-03"}]
        return manual

    def test_manual_checks_complete_without_fabricated_exit_codes(self):
        self.validate(self.manual_execution(), True)

    def test_manual_checks_reject_missing_evidence_failure_or_fake_exit_code(self):
        for field, value in (("evidence", ""), ("result", "failed"), ("exit_code", 0), ("kind", "unknown")):
            with self.subTest(field=field):
                manual = self.manual_execution()
                manual["tasks"][0]["commands"][0][field] = value
                self.validate(manual, False)
        for field, value in (("evidence", ""), ("result", "failed"), ("exit_code", 0)):
            with self.subTest(cumulative_field=field):
                manual = self.manual_execution()
                manual["cumulative_verification"][0][field] = value
                self.validate(manual, False)

    def test_automatic_checks_cannot_drop_exit_code(self):
        self.execution["tasks"][0]["commands"][0]["exit_code"] = None
        self.validate(self.execution, False)

    def test_mixed_verification_does_not_mask_failed_automation(self):
        mixed = self.manual_execution()
        manual = mixed["tasks"][0]["commands"][0]
        manual["run_id"] = "RUN-02"
        manual_test = mixed["tasks"][0]["tests"][0]
        manual_test.update(test_id="T-02", run_id="RUN-02")
        mixed["tasks"][0]["commands"].insert(0, self.command)
        mixed["tasks"][0]["tests"].insert(0, self.test)
        mixed["cumulative_verification"] = [
            {**self.command, "run_id": "RUN-03"}, {**manual, "run_id": "RUN-04", "planned_run_id": "RUN-02"},
        ]
        self.validate(mixed, True)
        mixed["tasks"][0]["commands"][0]["exit_code"] = 1
        self.validate(mixed, False)

    def test_pending_manual_observation_is_not_completed_evidence(self):
        pending = self.manual_execution()
        pending.update(status="in_progress", finished_at=None, final_diff_review="not_run", cumulative_verification=[])
        task = pending["tasks"][0]
        task.update(status="in_progress", diff_review="not_run")
        task["commands"][0].update(actual=None, recorded_at=None, evidence=None, result="not_run")
        task["tests"][0].update(actual=None, recorded_at=None, evidence=None, status="not_run")
        self.validate(pending, True)
        pending.update(status="completed", finished_at="2026-01-01T00:04:00Z", final_diff_review="passed")
        task.update(status="completed", diff_review="passed")
        self.validate(pending, False)

    def test_cumulative_manual_success_cannot_replace_failed_automation(self):
        mixed = self.manual_execution()
        manual = mixed["cumulative_verification"][0]
        failed = {**self.command, "run_id": "RUN-04", "exit_code": 1, "result": "failed"}
        # Even the same planned RUN must retain both verification methods.
        mixed["cumulative_verification"] = [failed, manual]
        self.validate(mixed, False)
        mixed["cumulative_verification"] = [manual, failed]
        self.validate(mixed, False)
        # A real successful rerun of the command resolves its own failure.
        mixed["cumulative_verification"].append({**self.command, "run_id": "RUN-05"})
        self.validate(mixed, True)

    def test_started_execution_requires_finalized_manifest(self):
        original = copy.deepcopy(self.manifest)
        for status in ("in_progress", "partial", "completed", "blocked", "superseded"):
            for changes in (
                {"status": "draft", "approved_at": None, "finalized_at": None},
                {"finalized_at": None},
                {"finalized_at": "{{INPUT:ISO-8601-or-null}}"},
            ):
                with self.subTest(status=status, changes=changes):
                    self.manifest = {**original, **changes}
                    execution = {**self.execution, "status": status}
                    self.validate(execution, False)

    def test_started_execution_rejects_unresolved_bindings(self):
        original = copy.deepcopy(self.manifest)
        cases = (
            ("execution", "manifest_sha256", "{{INPUT:64-lowercase-hex}}"),
            ("shared", "plan_package_id", "{{INPUT:plan-package-id}}"),
            ("shared", "execution_id", "{{INPUT:single-execution-id}}"),
            ("manifest", "approval_record", "{{INPUT:user-visible-conversation-or-tracker-identifier}}"),
            ("manifest", "execution_mode", "{{INPUT:inline|executing-plans|subagent-driven-development|provider}}"),
            ("manifest", "worktree_policy", "{{INPUT:current-checkout|isolated-worktree}}"),
            ("manifest", "commit_policy", "{{INPUT:none|task-local-commits|final-local-commit}}"),
            ("file", "design.md", "{{INPUT:64-lowercase-hex}}"),
            ("contract", "contracts/api.md", "{{INPUT:64-lowercase-hex}}"),
        )
        for kind, field, value in cases:
            with self.subTest(kind=kind, field=field):
                self.manifest = copy.deepcopy(original)
                execution = copy.deepcopy(self.execution)
                if kind in ("execution", "shared"):
                    execution[field] = value
                if kind in ("manifest", "shared"):
                    self.manifest[field] = value
                if kind == "file":
                    self.manifest["files"][field]["sha256"] = value
                if kind == "contract":
                    self.manifest["contract_files"] = {field: {"algorithm": "sha256", "sha256": value}}
                self.validate(execution, False)

    def test_not_started_template_allows_unresolved_inputs(self):
        self.manifest = json.loads((SKILL / "assets/manifest-template.json").read_text())
        execution = json.loads((SKILL / "assets/execution-template.json").read_text())
        self.validate(execution, True)
        # Approval can precede finalization without claiming execution started.
        self.manifest.update(status="approved", approved_at="2026-01-01T00:00:00Z", finalized_at=None)
        self.validate(execution, True)

    def test_finalized_started_states_remain_valid(self):
        for status in ("in_progress", "partial", "completed", "blocked", "superseded"):
            with self.subTest(status=status):
                self.validate({**self.execution, "status": status}, True)

    def test_finalized_superseded_history_remains_readable(self):
        self.manifest["status"] = "superseded"
        for status in ("completed", "superseded"):
            with self.subTest(status=status):
                self.validate({**self.execution, "status": status}, True)

    def pending_execution(self, root_status="in_progress", kind="command"):
        execution = copy.deepcopy(self.execution)
        execution.update(status=root_status, finished_at=None, final_diff_review="not_run",
                         cumulative_verification=[])
        if root_status == "not_started":
            execution.update(started_at=None, base_commit_sha=None)
        command = {**self.command, "actual": None, "recorded_at": None,
                   "exit_code": None, "result": "not_run"}
        if kind == "manual":
            command.update(kind="manual", evidence=None)
        test = {**self.test, "actual": None, "recorded_at": None, "evidence": None, "status": "not_run"}
        execution["tasks"][0].update(status="not_started", changed_files=[], diff_review="not_run",
                                      commit_sha=None, commands=[command], tests=[test])
        return execution

    def test_not_started_execution_rejects_observed_collections(self):
        self.manifest.update(status="draft", approved_at=None, finalized_at=None)
        self.validate(self.pending_execution("not_started"), True)
        for kind in ("command", "manual"):
            with self.subTest(pending_kind=kind):
                pending = self.pending_execution("not_started", kind)
                planned = {**pending["tasks"][0]["commands"][0], "run_id": "RUN-03"}
                pending["cumulative_verification"] = [planned]
                self.validate(pending, True)
        for collection in ("command", "manual", "test_failed", "test_blocked", "test_skipped",
                           "cumulative_command", "cumulative_manual"):
            with self.subTest(collection=collection):
                execution = self.pending_execution("not_started")
                task = execution["tasks"][0]
                if collection == "command":
                    task["commands"] = [self.command]
                elif collection == "manual":
                    task["commands"] = self.manual_execution()["tasks"][0]["commands"]
                elif collection.startswith("test_"):
                    task["tests"] = [{**self.test, "status": collection.removeprefix("test_")}]
                elif collection == "cumulative_command":
                    execution["cumulative_verification"] = self.execution["cumulative_verification"]
                else:
                    execution["cumulative_verification"] = self.manual_execution()["cumulative_verification"]
                self.validate(execution, False)

    def test_task_state_observation_matrix(self):
        # Literal contract expectations: pending observations / real observations.
        states = (
            ("not_started", True, False), ("in_progress", True, True),
            ("partial", True, True), ("completed", False, True),
            ("blocked", True, True), ("superseded", True, True),
        )
        for status, pending_allowed, observed_allowed in states:
            for kind in ("command", "manual"):
                for observed, accepted in ((False, pending_allowed), (True, observed_allowed)):
                    with self.subTest(status=status, kind=kind, observed=observed):
                        execution = self.pending_execution(kind=kind)
                        task = execution["tasks"][0]
                        task["status"] = status
                        if observed:
                            source = self.manual_execution() if kind == "manual" else self.execution
                            task.update(commands=source["tasks"][0]["commands"], tests=source["tasks"][0]["tests"])
                        if status == "completed":
                            task.update(diff_review="passed", changed_files=["src/example.py"])
                        self.validate(execution, accepted)

    def test_not_started_task_rejects_test_results_without_command_observation(self):
        for status in ("failed", "blocked", "skipped"):
            with self.subTest(status=status):
                execution = self.pending_execution()
                execution["tasks"][0]["tests"] = [{**self.test, "status": status}]
                self.validate(execution, False)

    def test_not_started_metadata_cannot_claim_completed_work(self):
        for root_status in ("not_started", "in_progress"):
            for field, value in (("changed_files", ["src/example.py"]), ("diff_review", "passed"),
                                 ("diff_review", "failed"), ("diff_review", "blocked"), ("commit_sha", "d" * 40)):
                with self.subTest(root_status=root_status, task_field=field, value=value):
                    self.manifest["commit_policy"] = "task-local-commits"
                    execution = self.pending_execution(root_status)
                    execution["tasks"][0][field] = value
                    self.validate(execution, False)
        self.manifest["commit_policy"] = "final-local-commit"
        for field, value in (("base_commit_sha", "a" * 40), ("final_commit_sha", "d" * 40),
                             ("final_diff_review", "passed"), ("final_diff_review", "failed"),
                             ("final_diff_review", "blocked")):
            with self.subTest(execution_field=field, value=value):
                execution = self.pending_execution("not_started")
                execution[field] = value
                self.validate(execution, False)

    def test_workdir_observation_matrix(self):
        for kind in ("command", "manual"):
            for collection in ("task", "cumulative"):
                for result, placeholder_allowed in (("not_run", True), ("passed", False),
                                                    ("failed", False), ("blocked", False)):
                    for workdir, accepted in ((".", True), ("tests/fixtures", True),
                                              ("{{INPUT:repository-relative-path}}", placeholder_allowed),
                                              ("", False), ("/outside", False), ("../outside", False)):
                        with self.subTest(kind=kind, collection=collection, result=result, workdir=workdir):
                            execution = self.pending_execution(kind=kind)
                            execution["tasks"][0]["status"] = "in_progress"
                            record = copy.deepcopy(execution["tasks"][0]["commands"][0])
                            record.update(workdir=workdir, result=result)
                            if result != "not_run":
                                record.update(actual="Inspect output", recorded_at=self.command["recorded_at"],
                                              exit_code=0 if result == "passed" else 1)
                                if kind == "manual":
                                    record.update(exit_code=None, evidence="evidence/checklist.md")
                            if collection == "task":
                                execution["tasks"][0]["commands"] = [record]
                            else:
                                record["run_id"] = "RUN-03"
                                execution["cumulative_verification"] = [record]
                            self.validate(execution, accepted)

    def test_worktree_identity_lifecycle_matrix(self):
        states = (("not_started", True), ("in_progress", False), ("partial", False),
                  ("completed", False), ("blocked", False), ("superseded", False))
        for policy in ("current-checkout", "isolated-worktree"):
            self.manifest["worktree_policy"] = policy
            for status, unresolved_allowed in states:
                for identity, accepted in ((None, unresolved_allowed),
                                            ("{{INPUT:repository-relative-identity-or-null}}", unresolved_allowed),
                                            (".", True), ("worktrees/example", True)):
                    with self.subTest(policy=policy, status=status, identity=identity):
                        execution = self.pending_execution("not_started") if status == "not_started" else copy.deepcopy(self.execution)
                        execution.update(status=status, worktree=identity)
                        self.validate(execution, accepted)

    def test_approval_finalization_time_order_before_execution(self):
        cases = (
            ("2026-01-01T00:00:00Z", "2026-01-01T00:01:00Z", True),
            ("2026-01-01T00:00:00Z", "2025-12-31T23:59:59Z", False),
            ("2026-01-01T08:00:00+08:00", "2026-01-01T00:00:00Z", True),
            ("2026-01-01T00:00:00Z", "2026-01-01T08:00:00+09:00", False),
            ("2026-01-01T00:00:00Z", "2025-12-31T23:00:00-01:00", True),
        )
        for approved, finalized, accepted in cases:
            with self.subTest(approved=approved, finalized=finalized):
                self.manifest.update(approved_at=approved, finalized_at=finalized)
                self.validate(self.pending_execution("not_started"), accepted, "manifest")

    def test_started_lifecycle_time_order(self):
        original = copy.deepcopy(self.manifest)
        for status in ("in_progress", "partial", "completed", "blocked", "superseded"):
            for owner, field, value in (
                ("manifest", "finalized_at", "2025-12-31T23:59:59Z"),
                ("execution", "started_at", "2026-01-01T00:00:30Z"),
                ("execution", "started_at", "2025-12-31T23:59:59Z"),
                ("execution", "finished_at", "2026-01-01T00:01:30Z"),
            ):
                with self.subTest(status=status, owner=owner, field=field, value=value):
                    self.manifest = copy.deepcopy(original)
                    execution = {**self.execution, "status": status}
                    target = self.manifest if owner == "manifest" else execution
                    target[field] = value
                    self.validate(execution, False, owner)

    def test_time_order_keeps_equal_instants_and_late_evidence(self):
        for manifest_status in ("approved", "superseded"):
            for kind in ("command", "manual"):
                for finalized, started, accepted in (
                    ("2026-01-01T08:02:00+08:00", "2026-01-01T00:02:00Z", True),
                    ("2026-01-01T08:02:00+07:00", "2026-01-01T00:02:00Z", False),
                    ("2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z", True),
                ):
                    with self.subTest(manifest_status=manifest_status, kind=kind, finalized=finalized):
                        self.manifest.update(status=manifest_status, finalized_at=finalized)
                        execution = self.manual_execution() if kind == "manual" else copy.deepcopy(self.execution)
                        execution.update(started_at=started, finished_at=started)
                        # recorded_at is actual recording time, possibly after completion.
                        for record in execution["tasks"][0]["commands"] + execution["tasks"][0]["tests"] + execution["cumulative_verification"]:
                            record["recorded_at"] = "2026-01-02T00:00:00Z"
                        self.validate(execution, accepted)

    def test_time_order_keeps_unresolved_template_and_unfinalized_approval(self):
        self.manifest = json.loads((SKILL / "assets/manifest-template.json").read_text())
        execution = json.loads((SKILL / "assets/execution-template.json").read_text())
        self.validate(execution, True)
        for finalized in (None, "{{INPUT:ISO-8601-or-null}}"):
            with self.subTest(finalized=finalized):
                self.manifest.update(status="approved", approved_at="2026-01-01T00:00:00Z", finalized_at=finalized)
                self.validate(execution, True)

    def test_finish_time_order_uses_timezone_instants(self):
        for finished, accepted in (
            ("2026-01-01T08:02:00+08:00", True),
            ("2026-01-01T08:02:00+09:00", False),
            ("2025-12-31T23:02:00-01:00", True),
            ("2026-01-01T00:03:00Z", True),
            ("2026-01-01T00:01:59Z", False),
        ):
            with self.subTest(finished=finished):
                self.validate({**self.execution, "finished_at": finished}, accepted)

    def test_invalid_time_values_report_errors_without_comparison_crashes(self):
        original = copy.deepcopy(self.manifest)
        for owner, field in (("manifest", "approved_at"), ("manifest", "finalized_at"),
                             ("execution", "started_at"), ("execution", "finished_at")):
            for value in ("invalid-time", "2026-01-01T00:00:00", []):
                with self.subTest(owner=owner, field=field, value=value):
                    self.manifest = copy.deepcopy(original)
                    execution = copy.deepcopy(self.execution)
                    target = self.manifest if owner == "manifest" else execution
                    target[field] = value
                    self.validate(execution, False, owner)
