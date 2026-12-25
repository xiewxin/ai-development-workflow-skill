"""Read-only execution checks shared by the publication script and the optional CLI."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys


SHA_PLACEHOLDER = "{{INPUT:64-lowercase-hex}}"


def validate_records(manifest_path, execution_path, add_error, *, details=False):
    """Keep template diagnostics stable. The CLI additionally reports record locations."""
    def actual_run(value):
        return identifier(value, "RUN") or (
            isinstance(value, str) and len(value) <= 64 and
            re.fullmatch(r"(?!RUN(?:-|$))[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*", value) is not None
        )

    def unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
        """Reject duplicate keys at every nesting level before schema validation."""
        value: dict[str, object] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("Duplicate JSON key")
            value[key] = item
        return value


    def load_json_template(path: Path) -> dict[str, object] | None:
        """Load a required JSON template without echoing private or malformed data."""
        if not path.is_file() or path.is_symlink():
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_json_object)
        except (OSError, ValueError, RecursionError):
            add_error(path, "計畫包 JSON")
            return None
        if not isinstance(value, dict):
            add_error(path, "計畫包 JSON")
            return None
        return value


    def require_mapping_keys(
        path: Path,
        value: object,
        required: set[str],
        rule: str,
        optional: set[str] | None = None,
    ) -> dict[str, object] | None:
        """Require an exact schema, with only explicitly supported optional keys."""
        if (
            not isinstance(value, dict)
            or not required.issubset(value)
            or not set(value).issubset(required | (optional or set()))
        ):
            if details:
                missing = required.difference(value) if isinstance(value, dict) else set()
                rule += (" " + location if location else "") + (" missing " + ", ".join(sorted(missing)) if missing else " schema")
            add_error(path, rule)
            return None
        return value


    location = ""
    sha_placeholder = SHA_PLACEHOLDER
    time_placeholder = "{{INPUT:ISO-8601-or-null}}"

    def text_value(value: object, placeholder: str | None = None) -> bool:
        return isinstance(value, str) and bool(value.strip()) and (
            "{{" not in value or value == placeholder
        )

    def sha(value: object) -> bool:
        return value == sha_placeholder or (
            isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None
        )

    def timestamp(value: object) -> bool:
        if value is None or value == time_placeholder:
            return True
        if not isinstance(value, str):
            return False
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is not None
        except ValueError:
            return False

    def observed_time(value: object) -> bool:
        return value not in (None, time_placeholder) and timestamp(value)

    def enum(value: object, choices: tuple[str, ...], template: bool = False) -> bool:
        return value in choices or (template and value == "{{INPUT:" + "|".join(choices) + "}}")

    def commit(value: object) -> bool:
        return value is None or (
            isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value) is not None
        )

    def identifier(value: object, prefix: str) -> bool:
        suffix = r"[A-Za-z]*" if prefix == "T" else ""
        return isinstance(value, str) and re.fullmatch(prefix + r"-[0-9]{2,}" + suffix, value) is not None

    def relative_path(value: object) -> bool:
        return isinstance(value, str) and bool(value) and not (
            value.startswith("/") or "\\" in value or ":" in value or "{{" in value
            or any(part in ("", "..") for part in value.split("/"))
        )

    def check(path: Path, condition: bool, field: str) -> None:
        """Only CLI diagnostics include paths. Field names come from the schema."""
        if not condition:
            kind = "manifest" if path == manifest_path else "execution"
            target = ".".join(part for part in (location, field) if part)
            add_error(path, kind + " 欄位" + (" " + target if details else ""))

    def check_time_order(path: Path, earlier: object, later: object, fields: str) -> None:
        if observed_time(earlier) and observed_time(later):
            check(path, datetime.fromisoformat(earlier.replace("Z", "+00:00"))
                  <= datetime.fromisoformat(later.replace("Z", "+00:00")), fields)

    manifest = load_json_template(manifest_path)
    if manifest is not None:
        require_mapping_keys(
            manifest_path,
            manifest,
            {
                "schema_version",
                "plan_package_id",
                "source_revision",
                "execution_id",
                "status",
                "approved_at",
                "finalized_at",
                "approval_record",
                "derived_tasks",
                "files",
                "execution_mode",
                "worktree_policy",
                "commit_policy",
                "authorization",
            },
            "manifest 欄位",
            optional={"contract_files"},
        )
        check(manifest_path, type(manifest.get("schema_version")) is int and manifest["schema_version"] == 1, "schema_version")
        check(manifest_path, text_value(manifest.get("plan_package_id"), "{{INPUT:plan-package-id}}"), "plan_package_id")
        check(manifest_path, manifest.get("source_revision") == "{{INPUT:40-or-64-lowercase-hex}}" or (manifest.get("source_revision") is not None and commit(manifest.get("source_revision"))), "source_revision")
        check(manifest_path, text_value(manifest.get("execution_id"), "{{INPUT:single-execution-id}}"), "execution_id")
        check(manifest_path, enum(manifest.get("status"), ("draft", "approved", "superseded"), True), "status")
        check(manifest_path, enum(manifest.get("execution_mode"), ("inline", "executing-plans", "subagent-driven-development", "provider"), True), "execution_mode")
        check(manifest_path, enum(manifest.get("worktree_policy"), ("current-checkout", "isolated-worktree"), True), "worktree_policy")
        check(manifest_path, enum(manifest.get("commit_policy"), ("none", "task-local-commits", "final-local-commit"), True), "commit_policy")
        for field in ("approved_at", "finalized_at"):
            check(manifest_path, timestamp(manifest.get(field)), field)
        check_time_order(manifest_path, manifest.get("approved_at"), manifest.get("finalized_at"), "approved_at <= finalized_at")
        check(manifest_path, text_value(manifest.get("approval_record"), "{{INPUT:user-visible-conversation-or-tracker-identifier}}"), "approval_record")
        if manifest.get("status") == "approved":
            check(manifest_path, manifest.get("approved_at") not in (None, time_placeholder), "approved_at")
        if manifest.get("finalized_at") not in (None, time_placeholder):
            check(manifest_path, manifest.get("status") in ("approved", "superseded"), "status")
        location = "files"
        files = require_mapping_keys(
            manifest_path,
            manifest.get("files"),
            {"design.md", "delivery.md", "implementation.md", "test-design.md"},
            "manifest 欄位",
        )
        if files is not None:
            for name, metadata in files.items():
                location = f"files[{name}]"
                item = require_mapping_keys(
                    manifest_path,
                    metadata,
                    {"algorithm", "sha256"},
                    "manifest 欄位",
                )
                if item is not None:
                    check(manifest_path, item.get("algorithm") == "sha256", "algorithm")
                    check(manifest_path, sha(item.get("sha256")), "sha256")
        location = ""
        contracts = manifest.get("contract_files", {})
        check(manifest_path, isinstance(contracts, dict), "contract_files")
        if isinstance(contracts, dict):
            for pos, (path, metadata) in enumerate(contracts.items()):
                location = f"contract_files[{pos}]"
                check(manifest_path, relative_path(path) and path.startswith("contracts/")
                      and "." not in path.split("/")
                      and path.endswith((".md", ".json")), "path")
                item = require_mapping_keys(manifest_path, metadata, {"algorithm", "sha256"}, "manifest 欄位")
                if item is not None:
                    check(manifest_path, item.get("algorithm") == "sha256", "algorithm")
                    check(manifest_path, sha(item.get("sha256")), "sha256")
        location = ""
        derived = manifest.get("derived_tasks")
        check(manifest_path, isinstance(derived, list), "derived_tasks")
        seen_tasks: set[str] = set()
        if isinstance(derived, list):
            for pos, task in enumerate(derived):
                location = f"derived_tasks[{pos}]"
                item = require_mapping_keys(manifest_path, task, {"task_id", "path", "sha256", "parent_implementation_sha256"}, "manifest 欄位")
                if item is None:
                    continue
                task_id = item.get("task_id")
                valid_id = identifier(task_id, "S")
                check(manifest_path, valid_id and task_id not in seen_tasks, "task_id")
                if valid_id:
                    seen_tasks.add(task_id)
                check(manifest_path, valid_id and item.get("path") == f"tasks/{task_id}.md", "path")
                for field in ("sha256", "parent_implementation_sha256"):
                    check(manifest_path, sha(item.get(field)) and item.get(field) != sha_placeholder, field)
                parent = files.get("implementation.md") if isinstance(files, dict) else None
                check(manifest_path, isinstance(parent, dict) and item.get("parent_implementation_sha256") == parent.get("sha256"), "parent_implementation_sha256")
        location = "authorization"
        authorization = require_mapping_keys(
            manifest_path,
            manifest.get("authorization"),
            {"external_actions"},
            "manifest 欄位",
        )
        if authorization is not None:
            location = "authorization.external_actions"
            external = require_mapping_keys(
                manifest_path,
                authorization.get("external_actions"),
                {"push", "pull_request", "merge", "release", "publish", "deploy", "remote_write", "api_mutation"},
                "manifest 欄位",
            )
            if external is not None:
                for action, value in external.items():
                    check(manifest_path, value == "separate_authorization", action)
        location = ""
    execution = load_json_template(execution_path)
    if execution is not None:
        require_mapping_keys(
            execution_path,
            execution,
            {"schema_version", "plan_package_id", "execution_id", "manifest_sha256", "base_commit_sha", "status", "started_at", "finished_at", "worktree", "tasks", "cumulative_verification", "final_commit_sha", "final_diff_review", "deviations", "remaining_risks"},
            "execution 欄位",
            optional={"ai_collaboration"},
        )
        check(execution_path, type(execution.get("schema_version")) is int and execution["schema_version"] == 1, "schema_version")
        check(execution_path, text_value(execution.get("plan_package_id"), "{{INPUT:plan-package-id}}"), "plan_package_id")
        check(execution_path, text_value(execution.get("execution_id"), "{{INPUT:single-execution-id}}"), "execution_id")
        check(execution_path, sha(execution.get("manifest_sha256")), "manifest_sha256")
        states = ("not_started", "in_progress", "partial", "completed", "blocked", "superseded")
        reviews = ("not_run", "passed", "failed", "blocked")
        check(execution_path, enum(execution.get("status"), states), "status")
        check(execution_path, enum(execution.get("final_diff_review"), reviews), "final_diff_review")
        check(execution_path, commit(execution.get("final_commit_sha")), "final_commit_sha")
        check(execution_path, commit(execution.get("base_commit_sha")), "base_commit_sha")
        for field in ("started_at", "finished_at"):
            check(execution_path, timestamp(execution.get(field)), field)
        worktree = execution.get("worktree")
        check(execution_path, worktree is None or relative_path(worktree) or worktree == "{{INPUT:repository-relative-identity-or-null}}", "worktree")
        if manifest is not None:
            for field in ("plan_package_id", "execution_id"):
                check(execution_path, execution.get(field) == manifest.get(field), field)
            if execution.get("base_commit_sha") is not None:
                check(execution_path, execution.get("base_commit_sha") == manifest.get("source_revision"), "base_commit_sha")
            if manifest.get("commit_policy") in ("none", "task-local-commits"):
                check(execution_path, execution.get("final_commit_sha") is None, "final_commit_sha")

        if execution.get("status") == "not_started":
            for field in ("started_at", "finished_at", "base_commit_sha", "final_commit_sha"):
                check(execution_path, execution.get(field) is None, field)
            check(execution_path, execution.get("final_diff_review") == "not_run", "final_diff_review")
        else:
            check(execution_path, observed_time(execution.get("started_at")), "started_at")
            check(execution_path, execution.get("base_commit_sha") is not None, "base_commit_sha")
            check(execution_path, relative_path(worktree), "worktree")
            check(execution_path, sha(execution.get("manifest_sha256")) and execution.get("manifest_sha256") != sha_placeholder, "manifest_sha256")
            for field in ("plan_package_id", "execution_id"):
                check(execution_path, text_value(execution.get(field)), field)
            if manifest is not None:
                # Superseded packages remain readable as history, not execution authority.
                # Publication groups binding errors under execution. The CLI names the source file.
                binding_path = manifest_path if details else execution_path
                check(binding_path, manifest.get("status") in ("approved", "superseded"), "status")
                for field in ("approved_at", "finalized_at"):
                    check(binding_path, observed_time(manifest.get(field)), field)
                check(binding_path, text_value(manifest.get("approval_record")), "approval_record")
                for field, choices in (
                    ("execution_mode", ("inline", "executing-plans", "subagent-driven-development", "provider")),
                    ("worktree_policy", ("current-checkout", "isolated-worktree")),
                    ("commit_policy", ("none", "task-local-commits", "final-local-commit")),
                ):
                    check(binding_path, enum(manifest.get(field), choices), field)
                for field in ("files", "contract_files"):
                    entries = manifest.get(field, {})
                    check(binding_path, isinstance(entries, dict), field)
                    if isinstance(entries, dict):
                        for pos, (name, metadata) in enumerate(entries.items()):
                            # File names are fixed only after the exact-schema check.
                            entry = name if field == "files" and files is not None else pos
                            check(binding_path, isinstance(metadata, dict) and sha(metadata.get("sha256"))
                                  and metadata.get("sha256") != sha_placeholder, f"{field}[{entry}].sha256")
        if execution.get("finished_at") is not None:
            check(execution_path, observed_time(execution.get("finished_at")), "finished_at")
        if manifest is not None:
            check_time_order(execution_path, manifest.get("finalized_at"), execution.get("started_at"), "manifest.finalized_at <= started_at")
        check_time_order(execution_path, execution.get("started_at"), execution.get("finished_at"), "started_at <= finished_at")

        command_run_ids: set[str] = set()

        def latest_tests_passed(items: object) -> bool:
            if not isinstance(items, list) or not items:
                return False
            latest: dict[str, dict] = {}
            for item in items:
                if not isinstance(item, dict) or not isinstance(item.get("test_id"), str):
                    return False
                latest[item["test_id"]] = item
            return all(item.get("status") == "passed" for item in latest.values())

        # A wrapper may exit successfully while reporting a failed test suite.
        PLAN_ONLY = re.compile(
            r"^(?:(?:只|仅)(?:有|是|提供)?(?:测试)?计划|计划[执執]行|预期结果|待联调|not (?:run|executed|tested)\b)"
            r"|(?:^|[，,；;。])\s*(?:本次测试|本次|测试|本项|实际|用例|当前)?(?:尚未|还未|未|待)"
            r"(?:执行|執行|运行|運行|验证|驗證|测试|測試|实测|實測|开展)\s*(?=$|[，。；、,;：:.!！])",
            re.I,
        )
        FAILED_COUNT = re.compile(
            r"(?:失[败敗](?:[数數]|[项項][数數])?|错误数|錯誤數|\bfailures?\b|\berrors\b)\s*[:：=]?\s*[1-9]\d*"
            r"|\b(?:error|failed)\b\s*[:：=]\s*[1-9]\d*"
            r"|(?<!\d)[1-9]\d*\s*(?:[项項条條个個]失[败敗]|failed\b|failures?\b|errors?\b)"
            r"|\b[1-9]\d*\s+(?:(?!passed\b|\d+\b)[\w.-]+\s+){1,5}(?:failures|errors)\b",
            re.I,
        )
        NEGATIVE_STATUS = re.compile(
            r"(?:fail(?:ed)?|failures?|errors?|blocked|skipped|(?:[测測][试試])?失[败敗]|未[执執]行|not_run)[!！。.]*",
            re.I,
        )
        # Match runner verdicts at the start of a line, not expected business failures.
        FAILURE_LINE = re.compile(
            r"^\s*(?:FAIL(?:ED)?\s+\S+\.(?:php|py|[jt]sx?)(?:\b|::)"
            r"|(?:[测測][试試])?失[败敗]\s*[:：]\s*(?!\s*\d)\S)",
            re.I | re.M,
        )
        EMPTY_RUN = re.compile(
            r"\bno tests? (?:ran|executed|collected|found)\b|\bran 0 tests?\b"
            r"|\b0 tests? (?:ran|executed|collected|found|completed)\b|\btests?\s*[:=]\s*0\b"
            r"|\b0 passed\b|\bpassed\s*[:=]\s*0\b|(?<!\d)[0零]\s*[项項个個]?\s*[测測][试試]",
            re.I,
        )
        PARTIAL_RUN = re.compile(
            # Ignore only the downstream action count. A later test skip still counts.
            r"(?:未[执執]行|未[测測][试試]|尚未[运運]行|\bskipped\b|[跳略][过過]"
            r"(?!\s*[:：=]?\s*\d+\s*[个個项項条條]?\s*下游(?:任[务務]|步[骤驟]|操作|[动動]作)\b))"
            r"\s*[:：=]?\s*([1-9]\d*)"
            r"|(?<!\d)([1-9]\d*)\s*(?:skipped\b|[项条个項條個]?(?:用例|测试|測試)?(?:未[执執]行|未[测測][试試]|尚未[运運]行|[跳略][过過]))",
            re.I,
        )
        PASSED_COUNT = re.compile(
            r"(?<!\d)(\d+)\s*(?:passed\b|[项項]?通[过過])|(?:\bpassed\s*[:=]|通[过過]\s*[:：=]?)\s*(\d+)", re.I
        )

        def clear_result(text: object, *, allow_partial: bool = False) -> bool:
            if not text_value(text):
                return False
            text = text.strip()
            counts = summary_counts(text)
            if counts is not None:
                passed, failed, skipped = counts
                return passed > 0 and not failed and (allow_partial or not skipped)
            return not (NEGATIVE_STATUS.fullmatch(text) or FAILURE_LINE.search(text) or FAILED_COUNT.search(text)
                        or EMPTY_RUN.search(text) or PLAN_ONLY.search(text)
                        or re.search(r"\bexit_code\s*[:=]\s*-?[1-9]\d*", text)
                        or (not allow_partial and PARTIAL_RUN.search(text)))

        def case_statuses(tests: list) -> dict:
            by_run = {}
            for test in tests:
                if not isinstance(test, dict) or not isinstance(test.get("run_id"), str):
                    continue
                if isinstance(test.get("test_id"), str):
                    by_run.setdefault(test["run_id"], {})[test["test_id"]] = test.get("status")
            return by_run

        def mixed_counts_match(observations: dict, by_run: dict) -> bool:
            # A passed case cannot silently absorb an unaccounted skip in its run.
            for run, cases in by_run.items():
                summary = str(observations.get(run, {}).get("result", ""))
                counts = summary_counts(summary)
                if counts is not None:
                    passed, _, skipped = counts
                    if skipped and "passed" in cases.values():
                        if passed != sum(v == "passed" for v in cases.values()):
                            return False
                        if skipped != sum(v in ("skipped", "not_run") for v in cases.values()):
                            return False
                    continue
                skips = PARTIAL_RUN.findall(summary)
                if not skips or "passed" not in cases.values():
                    continue
                if {int(a or b) for a, b in skips} != {sum(v in ("skipped", "not_run") for v in cases.values())}:
                    return False
                passes = PASSED_COUNT.findall(summary)
                if passes and {int(a or b) for a, b in passes} != {sum(v == "passed" for v in cases.values())}:
                    return False
            return True

        def valid_evidence(item, *, per_case=False):
            # A structured locator is an identifier, not a runner verdict.
            suffix = f"#{item.get('run_id')}"
            if per_case:
                suffix += f"/{item.get('test_id')}"
            evidence = item.get("evidence")
            return has_source(evidence, suffix) or clear_result(evidence)

        def observation_failure(item: dict, *, per_case: bool = False) -> str | None:
            """Return the first failing field under the existing success rules."""
            if item.get("kind", "command") == "manual":
                if item.get("result") != "passed":
                    return "result"
                if item.get("exit_code") is not None:
                    return "exit_code"
                return None if valid_evidence(item) else "evidence"
            if item.get("exit_code") != 0:
                return "exit_code"
            # Only a linked test has a matching per-case breakdown of skipped items.
            return None if clear_result(item.get("result"), allow_partial=per_case) else "result"

        def retries_resolved(observations: dict, by_run: dict) -> bool:
            # A failed suite retry without case observations invalidates earlier passes
            # in that group. Unrelated successes cannot restore them.
            groups = {}
            for run, record in observations.items():
                group = (record.get("kind", "command"), record.get("planned_run_id"), record.get("workdir"))
                if not all(isinstance(value, str) for value in group):
                    continue
                states = groups.setdefault(group, {})
                if observation_failure(record):
                    for case in states:
                        states[case] = False
                for case, status in by_run.get(run, {}).items():
                    if status == "passed":
                        states[case] = True
            return all(all(states.values()) for states in groups.values())

        def check_cumulative(items: object) -> None:
            if not isinstance(items, list) or not items:
                check(execution_path, False, "cumulative_verification")
                return
            latest = {}
            for pos, item in enumerate(items):
                if not isinstance(item, dict) or item.get("result") == "not_run":
                    check(execution_path, False, f"cumulative_verification[{pos}].result")
                    return
                planned, actual, workdir = (item.get(key) for key in ("planned_run_id", "actual", "workdir"))
                # commands() has already located invalid grouping fields.
                if not isinstance(actual, str) or not isinstance(workdir, str):
                    return
                if planned is not None and not isinstance(planned, str):
                    return
                kind = item.get("kind", "command")
                if not isinstance(kind, str):
                    return
                key = (kind, "planned", planned, workdir) if planned is not None else (kind, "actual", actual, workdir)
                latest[key] = (pos, item)
            for pos, item in latest.values():
                failure = observation_failure(item)
                if failure:
                    check(execution_path, False, f"cumulative_verification[{pos}].{failure}")

        def commands(items: object, *, allow_observed: bool = True) -> None:
            check(execution_path, isinstance(items, list), "")
            if not isinstance(items, list):
                return
            nonlocal location
            parent = location
            for position, command in enumerate(items):
                location = f"{parent}[{position}]"
                is_manual = isinstance(command, dict) and command.get("kind") == "manual"
                record = require_mapping_keys(execution_path, command, {"run_id", "planned_run_id", "workdir", "actual", "recorded_at", "exit_code", "result"}, "execution 欄位", optional={"kind", "evidence"} if is_manual else {"kind"})
                if record is None:
                    continue
                check(execution_path, actual_run(record.get("run_id")), "run_id")
                run_id = record.get("run_id")
                if isinstance(run_id, str):
                    check(execution_path, run_id not in command_run_ids, "run_id")
                    command_run_ids.add(run_id)
                check(execution_path, record.get("planned_run_id") is None or identifier(record.get("planned_run_id"), "RUN"), "planned_run_id")
                workdir = record.get("workdir")
                check(execution_path, relative_path(workdir) or (
                    record.get("result") == "not_run" and workdir == "{{INPUT:repository-relative-path}}"
                ), "workdir")
                check(execution_path, timestamp(record.get("recorded_at")), "recorded_at")
                check(execution_path, text_value(record.get("result")), "result")
                if not allow_observed:
                    check(execution_path, record.get("result") == "not_run", "result")
                check(execution_path, enum(record.get("kind", "command"), ("command", "manual")), "kind")
                if is_manual:
                    check(execution_path, record.get("exit_code") is None, "exit_code")
                    check(execution_path, enum(record.get("result"), ("not_run", "passed", "failed", "blocked")), "result")
                    check(execution_path, record.get("evidence") is None if record.get("result") == "not_run" else text_value(record.get("evidence")), "evidence")
                if record.get("result") == "not_run":
                    for field in ("actual", "recorded_at", "exit_code"):
                        check(execution_path, record.get(field) is None, field)
                else:
                    check(execution_path, text_value(record.get("actual")), "actual")
                    check(execution_path, is_manual or type(record.get("exit_code")) is int, "exit_code")
                    check(execution_path, record.get("recorded_at") not in (None, time_placeholder), "recorded_at")

            location = parent

        tasks = execution.get("tasks")
        execution_task_ids: set[str] = set()
        if not isinstance(tasks, list) or not tasks:
            check(execution_path, False, "tasks")
        else:
            for index, task in enumerate(tasks):
                location = f"tasks[{index}]"
                item = require_mapping_keys(
                    execution_path,
                    task,
                    {"task_id", "status", "changed_files", "commands", "tests", "diff_review", "commit_sha"},
                    "execution 欄位",
                )
                if item is None:
                    continue
                check(execution_path, identifier(item.get("task_id"), "S"), "task_id")
                task_id = item.get("task_id")
                if isinstance(task_id, str):
                    check(execution_path, task_id not in execution_task_ids, "task_id")
                    execution_task_ids.add(task_id)
                check(execution_path, enum(item.get("status"), states), "status")
                check(execution_path, enum(item.get("diff_review"), reviews), "diff_review")
                check(execution_path, commit(item.get("commit_sha")), "commit_sha")
                if manifest is not None and manifest.get("commit_policy") in ("none", "final-local-commit"):
                    check(execution_path, item.get("commit_sha") is None, "commit_sha")
                if execution.get("status") == "not_started":
                    check(execution_path, item.get("status") == "not_started", "status")
                if item.get("status") == "not_started":
                    check(execution_path, item.get("changed_files") == [], "changed_files")
                    check(execution_path, item.get("diff_review") == "not_run", "diff_review")
                    check(execution_path, item.get("commit_sha") is None, "commit_sha")
                changed = item.get("changed_files")
                check(execution_path, isinstance(changed, list), "changed_files")
                if isinstance(changed, list):
                    for pos, path in enumerate(changed):
                        check(execution_path, relative_path(path), f"changed_files[{pos}]")
                location += ".commands"
                commands(item.get("commands"), allow_observed=item.get("status") != "not_started")
                task_commands = item.get("commands")
                location = f"tasks[{index}]"
                task_observations = {
                    record.get("run_id"): record for record in task_commands
                    if isinstance(record, dict) and isinstance(record.get("run_id"), str)
                } if isinstance(task_commands, list) else {}
                tests = item.get("tests")
                check(execution_path, isinstance(tests, list), "tests")
                if isinstance(tests, list):
                    statuses = case_statuses(tests)
                    check(execution_path, mixed_counts_match(task_observations, statuses), "tests")
                    if item.get("status") == "completed":
                        check(execution_path, retries_resolved(task_observations, statuses), "commands")
                    for pos, test in enumerate(tests):
                        location = f"tasks[{index}].tests[{pos}]"
                        record = require_mapping_keys(execution_path, test, {"test_id", "run_id", "actual", "recorded_at", "evidence", "status"}, "execution 欄位")
                        if record is None:
                            continue
                        if item.get("status") == "not_started":
                            check(execution_path, record.get("status") == "not_run", "status")
                        check(execution_path, identifier(record.get("test_id"), "T"), "test_id")
                        check(execution_path, actual_run(record.get("run_id")), "run_id")
                        observation = task_observations.get(record.get("run_id")) if isinstance(record.get("run_id"), str) else None
                        check(execution_path, observation is not None, "run_id")
                        if record.get("status") == "passed":
                            if observation is not None and observation_failure(observation, per_case=True):
                                check(execution_path, False, "status")
                            check(execution_path, clear_result(record.get("actual")), "actual")
                            check(execution_path, valid_evidence(record, per_case=True), "evidence")
                        check(execution_path, enum(record.get("status"), ("not_run", "passed", "failed", "blocked", "skipped")), "status")
                        check(execution_path, timestamp(record.get("recorded_at")), "recorded_at")
                        if record.get("status") == "not_run":
                            for field in ("actual", "recorded_at", "evidence"):
                                check(execution_path, record.get(field) is None, field)
                        else:
                            for field in ("actual", "evidence"):
                                check(execution_path, text_value(record.get(field)), field)
                            check(execution_path, record.get("recorded_at") not in (None, time_placeholder), "recorded_at")
                location = f"tasks[{index}]"
                if item.get("status") == "completed":
                    if manifest is not None and manifest.get("commit_policy") == "task-local-commits":
                        check(execution_path, item.get("commit_sha") is not None and commit(item.get("commit_sha")), "commit_sha")
                    check(execution_path, item.get("diff_review") == "passed", "diff_review")
                    check(execution_path, latest_tests_passed(tests), "tests")
                    command_records = item.get("commands")
                    check(execution_path, isinstance(command_records, list) and bool(command_records) and all(isinstance(command, dict) and command.get("result") != "not_run" for command in command_records), "commands")
                    if isinstance(command_records, list) and command_records and isinstance(command_records[-1], dict):
                        failure = observation_failure(command_records[-1])
                        if failure:
                            check(execution_path, False, f"commands[{len(command_records) - 1}].{failure}")
        location = "cumulative_verification"
        commands(execution.get("cumulative_verification"), allow_observed=execution.get("status") != "not_started")
        location = ""
        deviations = execution.get("deviations")
        check(execution_path, isinstance(deviations, list), "deviations")
        if isinstance(deviations, list):
            for pos, deviation in enumerate(deviations):
                location = f"deviations[{pos}]"
                item = require_mapping_keys(execution_path, deviation, {"task_id", "original_step", "new_fact", "impact", "requires_reapproval", "resolution"}, "execution 欄位")
                if item is not None:
                    check(execution_path, type(item.get("requires_reapproval")) is bool, "requires_reapproval")
                    check(execution_path, item.get("task_id") is None or identifier(item.get("task_id"), "S"), "task_id")
                    for field in ("original_step", "new_fact", "impact", "resolution"):
                        check(execution_path, text_value(item.get(field)), field)
        location = ""
        for field in ("remaining_risks", "ai_collaboration"):
            if field == "ai_collaboration" and field not in execution:
                continue
            values = execution.get(field)
            check(execution_path, isinstance(values, list), field)
            if isinstance(values, list):
                for pos, value in enumerate(values):
                    check(execution_path, text_value(value), f"{field}[{pos}]")
        if execution.get("status") == "completed":
            if manifest is not None and manifest.get("commit_policy") == "final-local-commit":
                check(execution_path, execution.get("final_commit_sha") is not None and commit(execution.get("final_commit_sha")), "final_commit_sha")
            check(execution_path, observed_time(execution.get("finished_at")), "finished_at")
            check(execution_path, execution.get("final_diff_review") == "passed", "final_diff_review")
            check(execution_path, isinstance(tasks, list) and bool(tasks) and all(isinstance(task, dict) and task.get("status") == "completed" for task in tasks), "tasks")
            cumulative = execution.get("cumulative_verification")
            check_cumulative(cumulative)

    return manifest, execution


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mapping(text):
    # This opt-in table has one fixed position. Never search prose or later headings.
    blocks = text.split("\n\n", 3)
    if text.count("\n## 交付測試清單\n") != 1:
        return {}
    if len(blocks) < 3 or not re.fullmatch(r"# [^\n]+", blocks[0]) or blocks[1] != "## 交付測試清單":
        return {}
    rows = blocks[2].splitlines()
    if len(blocks) == 4 and not blocks[3].startswith("## "):
        return {}
    if rows[:2] != ['| 情境 ID | 驗證類型 | 執行 ID／方式 | 交付阻斷標準 | Task ID |', '| --- | --- | --- | --- | --- |']:
        return {}
    plan = {}
    for row in rows[2:]:
        match = re.fullmatch(r"\| (T-[0-9]{2,}[A-Za-z]*) \| (自動化|手動) \| (RUN-[0-9]{2,}) \| [^|]+ \| (S-[0-9]{2,}) \|", row)
        if not match:
            return {}
        case, mode, planned, task = match.groups()
        if case in plan:
            return {}
        plan[case] = (task, planned, "manual" if mode == "手動" else "command")
    return plan


def summary_counts(text):
    """Read only the complete, three-field format. Keep legacy text handling separate."""
    match = re.fullmatch(r"([0-9]+) passed, ([0-9]+) failed, ([0-9]+) skipped", text)
    return tuple(map(int, match.groups())) if match else None


def has_source(evidence, suffix):
    """Check the locator only. A reviewer must still inspect the underlying artifact."""
    if not isinstance(evidence, str) or not evidence.endswith(suffix):
        return False
    source = evidence[:-len(suffix)]
    return all(part not in ("", ".", "..") and re.fullmatch(r"[A-Za-z0-9_.-]+", part)
               for part in source.split("/"))


def latest_runs(records, label, gaps, tests=None):
    """Only compare retries for the same method, plan (or operation) and workdir."""
    latest = {}
    for record in records:
        if record["result"] == "not_run":
            gaps.append(f"{label} {record['run_id']} not_run")
            continue
        planned = record["planned_run_id"]
        # Only cumulative checks can retry by command without a plan ID.
        identity = planned or (record["actual"] if tests is None else record["run_id"])
        group = (record.get("kind", "command"), planned, identity, record["workdir"])
        latest[group] = record
    for record in latest.values():
        run = record["run_id"]
        where = f"{label} {run}"
        result = record["result"]
        counts = summary_counts(result)
        success = result == "passed"
        if counts:
            passed, failed, skipped = counts
            success = passed > 0 and failed == skipped == 0
            linked = sum(t["run_id"] == run and t["status"] == "passed" for t in (tests or ()))
            if linked and linked != passed:
                gaps.append(where + " counts")
        if record["exit_code"] not in (0, None) or not success:
            gaps.append(where + " result")
        if record.get("kind") == "manual" and not has_source(record["evidence"], "#" + run):
            gaps.append(where + " manual evidence")
    return {record["run_id"] for record in latest.values()}


def audit(root, selected, errors, gaps):
    mp, ep = root / "manifest.json", root / "execution.json"
    digest(ep)
    version = digest(mp)
    m, e = validate_records(mp, ep, lambda p, s: errors.append(p.name + " " + s), details=True)
    if m is None or e is None:
        errors.append("manifest.json / execution.json")
    if errors:
        return
    if e["manifest_sha256"] == SHA_PLACEHOLDER and e["status"] == "not_started":
        gaps.append("manifest digest pending")
    elif e["manifest_sha256"] != version:
        errors.append("execution.json manifest_sha256")
    files = {**m["files"], **m.get("contract_files", {})}
    for item in m["derived_tasks"]:
        files[item["path"]] = item
    for name, meta in files.items():
        path = root
        for part in name.split("/"):
            if part in ("", ".", "..") or (path / part).is_symlink():
                raise ValueError
            path = path / part
        if e["status"] == "not_started" and meta["sha256"].startswith("{"):
            gaps.append("file digest pending")
        elif digest(path) != meta["sha256"]:
            errors.append("manifest.json files sha256 "+(name if name in m["files"] else "attachment"))
    if errors:
        return
    if m["status"] != "approved" or not m["finalized_at"] or e["status"] in ("not_started", "superseded", "blocked"):
        gaps.append("manifest/execution status")
    plan = mapping((root / "test-design.md").read_text(encoding="utf-8"))
    if not plan:
        gaps.append("test-design.md mapping")
    tasks = {t["task_id"]: t for t in e["tasks"]}
    if selected and selected not in tasks:
        errors.append("execution.json task_id")
    if not selected and e["status"] != "completed":
        gaps.append("execution.json status")
    for i, d in enumerate(e["deviations"]):
        if d["task_id"] is not None and d["task_id"] not in tasks:
            errors.append(f"deviations[{i}].task_id")
        if d["requires_reapproval"] and (not selected or d["task_id"] in (None, selected)):
            gaps.append(f"deviations[{i}] approval")
    for case, (owner, planned, mode) in plan.items():
        if not selected and owner not in tasks:
            gaps.append(owner + " " + case)
    for task_index, (owner, task) in enumerate(tasks.items()):
        task_path = f"execution.json tasks[{task_index}]"
        active = not selected or selected == owner
        if active and task["status"] != "completed":
            gaps.append(owner + " status")
        runs = {r["run_id"]: (pos, r) for pos, r in enumerate(task["commands"])}
        latest = latest_runs(task["commands"], owner, gaps, task["tests"]) if active else set()
        seen, cases = set(), {}
        for i, t in enumerate(task["tests"]):
            case, rid = t["test_id"], t["run_id"]
            location = f"{task_path}.tests[{i}]"
            if (case, rid) in seen:
                errors.append(location + " duplicate test_id/run_id")
            seen.add((case, rid))
            pos, r = runs[rid]
            command = f"{task_path}.commands[{pos}]"
            if not r["planned_run_id"]:
                errors.append(command + ".planned_run_id")
            if case in plan:
                expected_owner, planned, mode = plan[case]
                if expected_owner != owner:
                    errors.append(task_path + ".task_id mapping for " + location + ".test_id")
                if planned != r["planned_run_id"]:
                    errors.append(command + ".planned_run_id mapping")
                if mode != r.get("kind", "command"):
                    errors.append(command + ".kind mapping")
            if plan and case not in plan and active:
                gaps.append(location + " missing mapping")
            cases[case] = t
        if active and not any(spec[0] == owner for spec in plan.values()):
            gaps.append(owner + " no planned cases")
        if not active:
            continue
        for case, spec in plan.items():
            if spec[0] == owner and case not in cases:
                gaps.append(owner + " " + case + " missing")
        for case, t in cases.items():
            rid = t["run_id"]
            suffix = f"#{rid}/{case}"
            if rid not in latest or t["status"] != "passed":
                gaps.append(owner + " " + case + " latest")
            if not has_source(t["evidence"], suffix):
                gaps.append(owner + " " + case + " evidence")
    if not selected:
        latest_runs(e["cumulative_verification"], "cumulative_verification", gaps)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--stage", choices=("task", "repair", "delivery"), default="delivery")
    parser.add_argument("--task")
    options = parser.parse_args()
    errors, gaps = [], []
    try:
        if (options.stage == "delivery") != (options.task is None) or options.task == "":
            raise ValueError
        path = options.path
        if ".." in path.parts or any(p.is_symlink() for p in (path.absolute(), *path.absolute().parents)):
            raise ValueError
        root = path.parent if path.name == "execution.json" else path
        audit(root, options.task, errors, gaps)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
        errors.append("package path, encoding or record type")
    code = 1 if errors else 2 if gaps else 0
    print(("OK", "INVALID", "INCOMPLETE")[code], options.stage)
    for issue in dict.fromkeys(errors + gaps):
        print(issue)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
