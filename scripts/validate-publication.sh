#!/usr/bin/env bash

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
TARGET_ROOT="${1:-${REPO_ROOT}}"

if ! command -v python3 >/dev/null 2>&1; then
    echo "錯誤：python3 [執行環境]"
    exit 1
fi

ROOT_LINK_CHECK="${TARGET_ROOT}"
while [[ "${ROOT_LINK_CHECK}" != "/" && "${ROOT_LINK_CHECK}" == */ ]]; do
    ROOT_LINK_CHECK="${ROOT_LINK_CHECK%/}"
done
if [[ -L "${ROOT_LINK_CHECK}" ]]; then
    echo "錯誤：. [目標根目錄符號連結]"
    exit 1
fi

if [[ ! -d "${TARGET_ROOT}" ]]; then
    echo "錯誤：. [目標目錄]"
    exit 1
fi

python3 - "${TARGET_ROOT}" <<'PY'
from __future__ import annotations

import ipaddress
import json
import os
import re
import stat
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

# Publication diagnostics use UTF-8 even when a Windows pipe defaults to cp1252.
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

root = Path(os.path.abspath(sys.argv[1]))


def root_has_symlink(path: Path) -> bool:
    """Check every lexical root component with lstat without following targets."""
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        try:
            metadata = os.lstat(current)
        except OSError:
            print("錯誤：. [目標根目錄檢查]")
            sys.exit(1)
        if stat.S_ISLNK(metadata.st_mode):
            return True
    return False


if root_has_symlink(root):
    print("錯誤：. [目標根目錄符號連結]")
    sys.exit(1)

skill_name = "ai-development-workflow"
root_skill = root / "SKILL.md"
skill_root = root if root_skill.exists() or root_skill.is_symlink() else root / "skills" / skill_name
repository_mode = skill_root != root
errors: set[tuple[str, str, int | None]] = set()


def relative(path: Path) -> str:
    """Return a stable path relative to the validation root."""
    try:
        value = path.relative_to(root)
    except ValueError:
        value = Path(path.name)
    return value.as_posix() or "."


def add_error(path: Path, rule: str, line: int | None = None) -> None:
    """Record an error without retaining matched file content."""
    errors.add((relative(path), rule, line))


def read_text(path: Path) -> str:
    """Read strict UTF-8 text and reject binary-like content without echoing it."""
    if path.is_symlink():
        add_error(path, "符號連結")
        return ""
    try:
        raw = path.read_bytes()
    except OSError:
        add_error(path, "檔案讀取")
        return ""
    if b"\x00" in raw:
        add_error(path, "非文字內容")
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        add_error(path, "UTF-8 文字")
        return ""


def line_number(text: str, offset: int) -> int:
    """Convert a character offset to a one-based line number."""
    return text.count("\n", 0, offset) + 1


required_files = [
    "SKILL.md",
    "agents/openai.yaml",
    "references/requirement-plan.md",
    "references/test-design.md",
    "references/git-diff-review.md",
    "references/examples.md",
    "references/reference-timing.md",
    "references/skill-orchestration.md",
    "references/workflow-integration.md",
    "references/plan-package.md",
    "assets/requirement-plan-template.md",
    "assets/ai-collaboration-section-template.md",
    "assets/test-design-template.md",
    "assets/design-template.md",
    "assets/delivery-template.md",
    "assets/implementation-template.md",
    "assets/task-template.md",
    "assets/manifest-template.json",
    "assets/execution-template.json",
    "scripts/measure.py",
]
for required in required_files:
    candidate = skill_root / required
    if candidate.is_symlink():
        add_error(candidate, "符號連結")
    elif not candidate.is_file():
        add_error(candidate, "必要結構")

if repository_mode:
    repository_required_files = [
        "AGENTS.md",
        ".agents/adr/0001-runtime-boundary.md",
        ".agents/adr/0002-exitable-development-delivery-coordinator.md",
    ]
    for required in repository_required_files:
        candidate = root / required
        if candidate.is_symlink():
            add_error(candidate, "符號連結")
        elif not candidate.is_file():
            add_error(candidate, "必要倉庫結構")


def parse_frontmatter_scalar(value: str) -> str | None:
    """Parse the strict plain or JSON-quoted frontmatter scalar subset."""
    value = value.strip()
    if not value:
        return ""
    if value.startswith('"'):
        try:
            parsed = json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return None
        return parsed if isinstance(parsed, str) else None
    if value.startswith("'") or value[0] in "-?:,[]{}#&*!|>'%@`":
        return None
    if re.search(r":(?:\s|$)", value) or " #" in value:
        return None
    return value


def parse_double_quoted_string(value: str) -> str | None:
    """Parse a YAML double-quoted string through the compatible JSON subset."""
    value = value.strip()
    if len(value) < 2 or not value.startswith('"') or not value.endswith('"'):
        return None
    try:
        parsed = json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return None
    return parsed if isinstance(parsed, str) else None


def validate_frontmatter(path: Path) -> None:
    """Validate the constrained SKILL frontmatter contract."""
    if path.is_symlink() or not path.is_file():
        return
    text = read_text(path)
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        add_error(path, "frontmatter", 1)
        return
    try:
        closing = next(index for index in range(1, len(lines)) if lines[index].strip() == "---")
    except StopIteration:
        add_error(path, "frontmatter", 1)
        return

    values: dict[str, str] = {}
    key_lines: dict[str, int] = {}
    malformed = False
    for index, raw_line in enumerate(lines[1:closing], start=2):
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)", raw_line)
        if not match:
            add_error(path, "frontmatter", index)
            malformed = True
            continue
        key, raw_value = match.groups()
        if key in values:
            add_error(path, "frontmatter 重複欄位", index)
            malformed = True
        parsed_value = parse_frontmatter_scalar(raw_value)
        if parsed_value is None:
            add_error(path, "frontmatter 純量", index)
            malformed = True
            parsed_value = ""
        values[key] = parsed_value
        key_lines[key] = index

    if malformed or set(values) != {"name", "description"}:
        add_error(path, "frontmatter 欄位", 1)
    name = values.get("name", "")
    if name != skill_name or re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) is None:
        add_error(path, "Skill 名稱", key_lines.get("name", 1))
    description = values.get("description", "")
    if not description or not description.startswith("Use when"):
        add_error(path, "Skill 描述", key_lines.get("description", 1))


def interface_yaml_values(path: Path) -> tuple[bool, dict[str, str], dict[str, int]]:
    """Parse the strict OpenAI metadata YAML subset."""
    values: dict[str, str] = {}
    lines: dict[str, int] = {}
    if path.is_symlink() or not path.is_file():
        return False, values, lines
    source_lines = read_text(path).splitlines()
    allowed_keys = {"display_name", "short_description", "default_prompt"}
    has_interface = False
    for index, raw_line in enumerate(source_lines, start=1):
        if "\t" in raw_line:
            add_error(path, "openai.yaml 結構", index)
            continue
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        if raw_line == "interface:":
            if has_interface:
                add_error(path, "openai.yaml 結構", index)
            has_interface = True
            continue
        match = re.fullmatch(r"  ([a-z_][a-z0-9_]*): *(.*)", raw_line)
        if not match:
            add_error(path, "openai.yaml 結構", index)
            continue
        key, raw_value = match.groups()
        if not has_interface or key not in allowed_keys:
            add_error(path, "openai.yaml 結構", index)
            continue
        if key in values:
            add_error(path, "openai.yaml 重複欄位", index)
            continue
        values[key] = raw_value.strip()
        lines[key] = index
    return has_interface, values, lines


def validate_openai_yaml(path: Path) -> None:
    """Validate required OpenAI interface metadata."""
    has_interface, values, lines = interface_yaml_values(path)
    if not has_interface:
        add_error(path, "interface 區塊", 1)
    parsed_values: dict[str, str] = {}
    for key in ("display_name", "short_description", "default_prompt"):
        if key not in values:
            continue
        parsed = parse_double_quoted_string(values[key])
        if parsed is None:
            add_error(path, "openai.yaml 字串", lines.get(key, 1))
            continue
        parsed_values[key] = parsed
    display_name = parsed_values.get("display_name", "")
    short_description = parsed_values.get("short_description", "")
    default_prompt = parsed_values.get("default_prompt", "")
    if not display_name:
        add_error(path, "display_name", lines.get("display_name", 1))
    if not 25 <= len(short_description) <= 64:
        add_error(path, "short_description 長度", lines.get("short_description", 1))
    if "$ai-development-workflow" not in default_prompt:
        add_error(path, "default_prompt", lines.get("default_prompt", 1))


validate_frontmatter(skill_root / "SKILL.md")
validate_openai_yaml(skill_root / "agents" / "openai.yaml")


def handle_walk_error(error: OSError) -> None:
    """Record directory traversal failures without exposing exception details."""
    failed_path = Path(error.filename) if error.filename else root
    if not failed_path.is_absolute():
        failed_path = root / failed_path
    add_error(failed_path, "目錄讀取")


def all_files() -> list[Path]:
    """List public files, excluding repository-only process artifacts."""
    found: list[Path] = []
    process_artifact_roots = (
        {root / "docs" / "plans", root / "docs" / "specs"}
        if repository_mode
        else set()
    )
    for current, directories, filenames in os.walk(root, onerror=handle_walk_error):
        retained_directories: list[str] = []
        for name in sorted(directories):
            if name in {".git", ".idea"}:
                continue
            path = Path(current) / name
            if path.is_symlink():
                add_error(path, "符號連結")
                continue
            if path in process_artifact_roots:
                continue
            retained_directories.append(name)
        directories[:] = retained_directories
        for filename in sorted(filenames):
            if filename == ".git":
                continue
            path = Path(current) / filename
            if path.is_symlink():
                add_error(path, "符號連結")
                continue
            if path.is_file():
                found.append(path)
    return found


files = all_files()


def markdown_without_fenced_code(text: str) -> str:
    """Mask fenced code so example syntax is not mistaken for a link."""
    output: list[str] = []
    fence: str | None = None
    for raw_line in text.splitlines(keepends=True):
        match = re.match(r"^\s*(```+|~~~+)", raw_line)
        if match:
            marker = match.group(1)[0]
            fence = None if fence == marker else marker if fence is None else fence
            output.append("\n" if raw_line.endswith("\n") else "")
        elif fence is None:
            output.append(
                re.sub(r"(`+).*?\1", lambda match: " " * len(match.group(0)), raw_line)
            )
        else:
            output.append("\n" if raw_line.endswith("\n") else "")
    return "".join(output)


link_pattern = re.compile(r"!?\[[^\]\n]*\]\(([^)\n]+)\)")
reference_use_pattern = re.compile(r"!?\[([^\]\n]+)\]\[([^\]\n]*)\]")
reference_definition_pattern = re.compile(
    r"(?m)^[ \t]{0,3}\[([^\]\n]+)\]:\s*(?:<([^>\n]+)>|(\S+))"
)


def normalize_reference(label: str) -> str:
    """Normalize a Markdown reference label for case-insensitive lookup."""
    return " ".join(label.split()).casefold()


def validate_markdown_target(
    path: Path,
    text: str,
    target: str,
    offset: int,
    is_asset: bool,
) -> None:
    """Validate a Markdown target while allowing public and local anchors."""
    lowered = target.lower()
    if is_asset and "{{INPUT:" in target:
        return
    if not target or target.startswith("#") or lowered.startswith(("http://", "https://", "mailto:")):
        return
    path_part = unquote(target.split("#", 1)[0].split("?", 1)[0])
    if not path_part:
        return
    lexical_linked = Path(os.path.abspath(path.parent / path_part))
    try:
        lexical_relative = lexical_linked.relative_to(root)
    except ValueError:
        add_error(path, "Markdown 相對連結", line_number(text, offset))
        return
    if any(part in {".git", ".idea"} for part in lexical_relative.parts):
        add_error(path, "Markdown 排除目錄", line_number(text, offset))
        return
    try:
        linked = lexical_linked.resolve(strict=True)
        linked.relative_to(root)
    except (RuntimeError, OSError, ValueError):
        add_error(path, "Markdown 相對連結", line_number(text, offset))
        return


for path in files:
    if path.suffix.lower() not in {".md", ".markdown"}:
        continue
    text = markdown_without_fenced_code(read_text(path))
    try:
        path.relative_to(skill_root / "assets")
        is_asset = True
    except ValueError:
        is_asset = False
    for match in link_pattern.finditer(text):
        raw_target = match.group(1).strip()
        if raw_target.startswith("<") and ">" in raw_target:
            target = raw_target[1:raw_target.index(">")]
        else:
            target = raw_target.split(maxsplit=1)[0]
        validate_markdown_target(path, text, target, match.start(), is_asset)

    definitions: dict[str, tuple[str, int]] = {}
    for match in reference_definition_pattern.finditer(text):
        label = normalize_reference(match.group(1))
        target = match.group(2) or match.group(3) or ""
        definitions.setdefault(label, (target, match.start()))
        validate_markdown_target(path, text, target, match.start(), is_asset)
    for match in reference_use_pattern.finditer(text):
        line_start = text.rfind("\n", 0, match.start()) + 1
        if re.fullmatch(r"\s*#{1,6}\s*", text[line_start:match.start()]):
            continue
        label = normalize_reference(match.group(2) or match.group(1))
        if label not in definitions:
            add_error(path, "Markdown reference 未定義", line_number(text, match.start()))


def headings(path: Path) -> list[str]:
    """Extract normalized Markdown heading text."""
    if not path.is_file():
        return []
    result: list[str] = []
    for raw_line in read_text(path).splitlines():
        match = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", raw_line)
        if match:
            result.append(match.group(1).strip())
    return result


def validate_headings(path: Path, required: list[str]) -> None:
    """Require each publication template section by visible heading text."""
    present = headings(path)
    for expected in required:
        if not any(heading == expected or heading.startswith(expected + "／") for heading in present):
            add_error(path, "範本必填章節")


def markdown_section(path: Path, heading: str) -> str:
    """Return one level-two Markdown section without including later peers."""
    if not path.is_file():
        return ""
    lines = read_text(path).splitlines()
    start: int | None = None
    for index, line in enumerate(lines):
        if line.strip() == f"## {heading}":
            start = index + 1
            break
    if start is None:
        return ""
    end = len(lines)
    for index in range(start, len(lines)):
        if re.match(r"^#{1,2}\s+", lines[index]):
            end = index
            break
    return markdown_without_fenced_code("\n".join(lines[start:end]))


def validate_required_fields(
    path: Path,
    section_heading: str,
    subsection_headings: list[str],
    fields: list[str],
    rule: str,
) -> None:
    """Require exact subsection headings and field labels within one section."""
    section = markdown_section(path, section_heading)
    if not section:
        return
    section_lines = section.splitlines()
    for expected in subsection_headings:
        if f"### {expected}" not in section_lines:
            add_error(path, rule)
    for expected in fields:
        pattern = re.compile(rf"^- {re.escape(expected)}：")
        if not any(pattern.match(line) for line in section_lines):
            add_error(path, rule)


def validate_section_fields(
    path: Path,
    section_heading: str,
    fields: list[str],
    rule: str,
) -> None:
    """Require labels in bullets or table headers within one level-two section."""
    section = markdown_section(path, section_heading)
    if not section:
        return
    labels: list[str] = []
    for raw_line in section.splitlines():
        line = raw_line.strip()
        bullet = re.match(r"^- ([^:：]+)[：:]", line)
        if bullet:
            labels.append(bullet.group(1).strip())
        if line.startswith("|") and line.endswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if cells and not all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                labels.extend(cells)
    for expected in fields:
        if not any(expected in label.split("／") for label in labels):
            add_error(path, rule)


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
        value = json.loads(read_text(path), object_pairs_hook=unique_json_object)
    except ValueError:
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
        add_error(path, rule)
        return None
    return value


def validate_plan_package_json() -> None:
    """Check public template semantics, not approval or real package bytes."""
    sha_placeholder = "{{INPUT:64-lowercase-hex}}"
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

    def check(path: Path, condition: bool, kind: str) -> None:
        if not condition:
            add_error(path, kind + " 欄位")

    def check_time_order(path: Path, earlier: object, later: object, kind: str) -> None:
        if observed_time(earlier) and observed_time(later):
            check(path, datetime.fromisoformat(earlier.replace("Z", "+00:00"))
                  <= datetime.fromisoformat(later.replace("Z", "+00:00")), kind)

    manifest_path = skill_root / "assets" / "manifest-template.json"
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
        check(manifest_path, type(manifest.get("schema_version")) is int and manifest["schema_version"] == 1, "manifest")
        check(manifest_path, text_value(manifest.get("plan_package_id"), "{{INPUT:plan-package-id}}"), "manifest")
        check(manifest_path, manifest.get("source_revision") == "{{INPUT:40-or-64-lowercase-hex}}" or (manifest.get("source_revision") is not None and commit(manifest.get("source_revision"))), "manifest")
        check(manifest_path, text_value(manifest.get("execution_id"), "{{INPUT:single-execution-id}}"), "manifest")
        check(manifest_path, enum(manifest.get("status"), ("draft", "approved", "superseded"), True), "manifest")
        check(manifest_path, enum(manifest.get("execution_mode"), ("inline", "executing-plans", "subagent-driven-development", "provider"), True), "manifest")
        check(manifest_path, enum(manifest.get("worktree_policy"), ("current-checkout", "isolated-worktree"), True), "manifest")
        check(manifest_path, enum(manifest.get("commit_policy"), ("none", "task-local-commits", "final-local-commit"), True), "manifest")
        for field in ("approved_at", "finalized_at"):
            check(manifest_path, timestamp(manifest.get(field)), "manifest")
        check_time_order(manifest_path, manifest.get("approved_at"), manifest.get("finalized_at"), "manifest")
        check(manifest_path, text_value(manifest.get("approval_record"), "{{INPUT:user-visible-conversation-or-tracker-identifier}}"), "manifest")
        if manifest.get("status") == "approved":
            check(manifest_path, manifest.get("approved_at") not in (None, time_placeholder), "manifest")
        if manifest.get("finalized_at") not in (None, time_placeholder):
            check(manifest_path, manifest.get("status") in ("approved", "superseded"), "manifest")
        files = require_mapping_keys(
            manifest_path,
            manifest.get("files"),
            {"design.md", "delivery.md", "implementation.md", "test-design.md"},
            "manifest 欄位",
        )
        if files is not None:
            if set(files) != {
                "design.md",
                "delivery.md",
                "implementation.md",
                "test-design.md",
            }:
                add_error(manifest_path, "manifest 欄位")
            for metadata in files.values():
                item = require_mapping_keys(
                    manifest_path,
                    metadata,
                    {"algorithm", "sha256"},
                    "manifest 欄位",
                )
                if item is not None and item.get("algorithm") != "sha256":
                    add_error(manifest_path, "manifest 欄位")
                if item is not None:
                    check(manifest_path, sha(item.get("sha256")), "manifest")
        contracts = manifest.get("contract_files", {})
        check(manifest_path, isinstance(contracts, dict), "manifest")
        if isinstance(contracts, dict):
            for path, metadata in contracts.items():
                check(manifest_path, relative_path(path) and path.startswith("contracts/")
                      and "." not in path.split("/")
                      and path.endswith((".md", ".json")), "manifest")
                item = require_mapping_keys(manifest_path, metadata, {"algorithm", "sha256"}, "manifest 欄位")
                if item is not None:
                    check(manifest_path, item.get("algorithm") == "sha256" and sha(item.get("sha256")), "manifest")
        derived = manifest.get("derived_tasks")
        check(manifest_path, isinstance(derived, list), "manifest")
        seen_tasks: set[str] = set()
        if isinstance(derived, list):
            for task in derived:
                item = require_mapping_keys(manifest_path, task, {"task_id", "path", "sha256", "parent_implementation_sha256"}, "manifest 欄位")
                if item is None:
                    continue
                task_id = item.get("task_id")
                valid_id = identifier(task_id, "S")
                check(manifest_path, valid_id and task_id not in seen_tasks, "manifest")
                if valid_id:
                    seen_tasks.add(task_id)
                check(manifest_path, valid_id and item.get("path") == f"tasks/{task_id}.md", "manifest")
                for field in ("sha256", "parent_implementation_sha256"):
                    check(manifest_path, sha(item.get(field)) and item.get(field) != sha_placeholder, "manifest")
                parent = files.get("implementation.md") if isinstance(files, dict) else None
                check(manifest_path, isinstance(parent, dict) and item.get("parent_implementation_sha256") == parent.get("sha256"), "manifest")
        authorization = require_mapping_keys(
            manifest_path,
            manifest.get("authorization"),
            {"external_actions"},
            "manifest 欄位",
        )
        if authorization is not None:
            external = require_mapping_keys(
                manifest_path,
                authorization.get("external_actions"),
                {"push", "pull_request", "merge", "release", "publish", "deploy", "remote_write", "api_mutation"},
                "manifest 欄位",
            )
            if external is not None and any(
                value != "separate_authorization" for value in external.values()
            ):
                add_error(manifest_path, "manifest 欄位")

    execution_path = skill_root / "assets" / "execution-template.json"
    execution = load_json_template(execution_path)
    if execution is not None:
        require_mapping_keys(
            execution_path,
            execution,
            {"schema_version", "plan_package_id", "execution_id", "manifest_sha256", "base_commit_sha", "status", "started_at", "finished_at", "worktree", "tasks", "cumulative_verification", "final_commit_sha", "final_diff_review", "deviations", "remaining_risks"},
            "execution 欄位",
            optional={"ai_collaboration"},
        )
        check(execution_path, type(execution.get("schema_version")) is int and execution["schema_version"] == 1, "execution")
        check(execution_path, text_value(execution.get("plan_package_id"), "{{INPUT:plan-package-id}}"), "execution")
        check(execution_path, text_value(execution.get("execution_id"), "{{INPUT:single-execution-id}}"), "execution")
        check(execution_path, sha(execution.get("manifest_sha256")), "execution")
        states = ("not_started", "in_progress", "partial", "completed", "blocked", "superseded")
        reviews = ("not_run", "passed", "failed", "blocked")
        check(execution_path, enum(execution.get("status"), states), "execution")
        check(execution_path, enum(execution.get("final_diff_review"), reviews), "execution")
        check(execution_path, commit(execution.get("final_commit_sha")), "execution")
        check(execution_path, commit(execution.get("base_commit_sha")), "execution")
        for field in ("started_at", "finished_at"):
            check(execution_path, timestamp(execution.get(field)), "execution")
        worktree = execution.get("worktree")
        check(execution_path, worktree is None or relative_path(worktree) or worktree == "{{INPUT:repository-relative-identity-or-null}}", "execution")
        if manifest is not None:
            for field in ("plan_package_id", "execution_id"):
                check(execution_path, execution.get(field) == manifest.get(field), "execution")
            if execution.get("base_commit_sha") is not None:
                check(execution_path, execution.get("base_commit_sha") == manifest.get("source_revision"), "execution")
            if manifest.get("commit_policy") in ("none", "task-local-commits"):
                check(execution_path, execution.get("final_commit_sha") is None, "execution")

        if execution.get("status") == "not_started":
            check(execution_path, execution.get("started_at") is None and execution.get("finished_at") is None, "execution")
            check(execution_path, execution.get("base_commit_sha") is None
                  and execution.get("final_commit_sha") is None
                  and execution.get("final_diff_review") == "not_run", "execution")
        else:
            check(execution_path, observed_time(execution.get("started_at")) and execution.get("base_commit_sha") is not None, "execution")
            check(execution_path, relative_path(worktree), "execution")
            check(execution_path, sha(execution.get("manifest_sha256")) and execution.get("manifest_sha256") != sha_placeholder, "execution")
            for field in ("plan_package_id", "execution_id"):
                check(execution_path, text_value(execution.get(field)), "execution")
            if manifest is not None:
                # Superseded packages remain readable as history, not execution authority.
                check(execution_path, manifest.get("status") in ("approved", "superseded")
                      and observed_time(manifest.get("approved_at"))
                      and observed_time(manifest.get("finalized_at")), "execution")
                check(execution_path, text_value(manifest.get("approval_record")), "execution")
                for field, choices in (
                    ("execution_mode", ("inline", "executing-plans", "subagent-driven-development", "provider")),
                    ("worktree_policy", ("current-checkout", "isolated-worktree")),
                    ("commit_policy", ("none", "task-local-commits", "final-local-commit")),
                ):
                    check(execution_path, enum(manifest.get(field), choices), "execution")
                for field in ("files", "contract_files"):
                    entries = manifest.get(field, {})
                    check(execution_path, isinstance(entries, dict) and all(
                        isinstance(metadata, dict) and sha(metadata.get("sha256"))
                        and metadata.get("sha256") != sha_placeholder
                        for metadata in entries.values()
                    ), "execution")
        if execution.get("finished_at") is not None:
            check(execution_path, observed_time(execution.get("finished_at")), "execution")
        if manifest is not None:
            check_time_order(execution_path, manifest.get("finalized_at"), execution.get("started_at"), "execution")
        check_time_order(execution_path, execution.get("started_at"), execution.get("finished_at"), "execution")

        command_run_ids: set[str] = set()
        test_run_ids: list[str] = []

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
                skips = PARTIAL_RUN.findall(summary)
                if not skips or "passed" not in cases.values():
                    continue
                if {int(a or b) for a, b in skips} != {sum(v in ("skipped", "not_run") for v in cases.values())}:
                    return False
                passes = PASSED_COUNT.findall(summary)
                if passes and {int(a or b) for a, b in passes} != {sum(v == "passed" for v in cases.values())}:
                    return False
            return True

        def observation_passed(item: dict, *, per_case: bool = False) -> bool:
            if item.get("kind", "command") == "manual":
                return item.get("result") == "passed" and item.get("exit_code") is None and clear_result(item.get("evidence"))
            # Only a linked test has a matching per-case breakdown of skipped items.
            return item.get("exit_code") == 0 and clear_result(item.get("result"), allow_partial=per_case)

        def retries_resolved(observations: dict, by_run: dict) -> bool:
            # A failed suite retry without case observations invalidates earlier passes
            # in that group. Unrelated successes cannot restore them.
            groups = {}
            for run, record in observations.items():
                group = (record.get("kind", "command"), record.get("planned_run_id"), record.get("workdir"))
                if not all(isinstance(value, str) for value in group):
                    continue
                states = groups.setdefault(group, {})
                if not observation_passed(record):
                    for case in states:
                        states[case] = False
                for case, status in by_run.get(run, {}).items():
                    if status == "passed":
                        states[case] = True
            return all(all(states.values()) for states in groups.values())

        def latest_cumulative_passed(items: object) -> bool:
            if not isinstance(items, list) or not items:
                return False
            latest: dict[tuple[str, str, str, str], dict] = {}
            for item in items:
                if not isinstance(item, dict) or item.get("result") == "not_run":
                    return False
                planned, actual, workdir = (item.get(key) for key in ("planned_run_id", "actual", "workdir"))
                if not isinstance(actual, str) or not isinstance(workdir, str):
                    return False
                if planned is not None and not isinstance(planned, str):
                    return False
                kind = item.get("kind", "command")
                if not isinstance(kind, str):
                    return False
                key = (kind, "planned", planned, workdir) if planned is not None else (kind, "actual", actual, workdir)
                latest[key] = item
            return all(observation_passed(item) for item in latest.values())

        def commands(items: object, *, allow_observed: bool = True) -> None:
            check(execution_path, isinstance(items, list), "execution")
            if not isinstance(items, list):
                return
            for command in items:
                is_manual = isinstance(command, dict) and command.get("kind") == "manual"
                record = require_mapping_keys(execution_path, command, {"run_id", "planned_run_id", "workdir", "actual", "recorded_at", "exit_code", "result"}, "execution 欄位", optional={"kind", "evidence"} if is_manual else {"kind"})
                if record is None:
                    continue
                check(execution_path, identifier(record.get("run_id"), "RUN"), "execution")
                run_id = record.get("run_id")
                if isinstance(run_id, str):
                    check(execution_path, run_id not in command_run_ids, "execution")
                    command_run_ids.add(run_id)
                check(execution_path, record.get("planned_run_id") is None or identifier(record.get("planned_run_id"), "RUN"), "execution")
                workdir = record.get("workdir")
                check(execution_path, relative_path(workdir) or (
                    record.get("result") == "not_run" and workdir == "{{INPUT:repository-relative-path}}"
                ), "execution")
                check(execution_path, timestamp(record.get("recorded_at")), "execution")
                check(execution_path, text_value(record.get("result")), "execution")
                if not allow_observed:
                    check(execution_path, record.get("result") == "not_run", "execution")
                check(execution_path, enum(record.get("kind", "command"), ("command", "manual")), "execution")
                if is_manual:
                    check(execution_path, record.get("exit_code") is None and enum(record.get("result"), ("not_run", "passed", "failed", "blocked")), "execution")
                    check(execution_path, record.get("evidence") is None if record.get("result") == "not_run" else text_value(record.get("evidence")), "execution")
                if record.get("result") == "not_run":
                    check(execution_path, all(record.get(key) is None for key in ("actual", "recorded_at", "exit_code")), "execution")
                else:
                    check(execution_path, text_value(record.get("actual")) and (is_manual or type(record.get("exit_code")) is int) and record.get("recorded_at") not in (None, time_placeholder), "execution")

        tasks = execution.get("tasks")
        execution_task_ids: set[str] = set()
        if not isinstance(tasks, list) or not tasks:
            add_error(execution_path, "execution 欄位")
        else:
            for task in tasks:
                item = require_mapping_keys(
                    execution_path,
                    task,
                    {"task_id", "status", "changed_files", "commands", "tests", "diff_review", "commit_sha"},
                    "execution 欄位",
                )
                if item is None:
                    continue
                check(execution_path, identifier(item.get("task_id"), "S"), "execution")
                task_id = item.get("task_id")
                if isinstance(task_id, str):
                    check(execution_path, task_id not in execution_task_ids, "execution")
                    execution_task_ids.add(task_id)
                check(execution_path, enum(item.get("status"), states), "execution")
                check(execution_path, enum(item.get("diff_review"), reviews), "execution")
                check(execution_path, commit(item.get("commit_sha")), "execution")
                if manifest is not None and manifest.get("commit_policy") in ("none", "final-local-commit"):
                    check(execution_path, item.get("commit_sha") is None, "execution")
                if execution.get("status") == "not_started":
                    check(execution_path, item.get("status") == "not_started", "execution")
                if item.get("status") == "not_started":
                    check(execution_path, item.get("changed_files") == []
                          and item.get("diff_review") == "not_run"
                          and item.get("commit_sha") is None, "execution")
                changed = item.get("changed_files")
                check(execution_path, isinstance(changed, list) and all(relative_path(path) for path in changed), "execution")
                commands(item.get("commands"), allow_observed=item.get("status") != "not_started")
                task_commands = item.get("commands")
                task_observations = {
                    record.get("run_id"): record for record in task_commands
                    if isinstance(record, dict) and isinstance(record.get("run_id"), str)
                } if isinstance(task_commands, list) else {}
                tests = item.get("tests")
                check(execution_path, isinstance(tests, list), "execution")
                if isinstance(tests, list):
                    statuses = case_statuses(tests)
                    check(execution_path, mixed_counts_match(task_observations, statuses), "execution")
                    if item.get("status") == "completed":
                        check(execution_path, retries_resolved(task_observations, statuses), "execution")
                    for test in tests:
                        record = require_mapping_keys(execution_path, test, {"test_id", "run_id", "actual", "recorded_at", "evidence", "status"}, "execution 欄位")
                        if record is None:
                            continue
                        if item.get("status") == "not_started":
                            check(execution_path, record.get("status") == "not_run", "execution")
                        check(execution_path, identifier(record.get("test_id"), "T") and identifier(record.get("run_id"), "RUN"), "execution")
                        if isinstance(record.get("run_id"), str):
                            test_run_ids.append(record["run_id"])
                        observation = task_observations.get(record.get("run_id")) if isinstance(record.get("run_id"), str) else None
                        check(execution_path, observation is not None, "execution")
                        if record.get("status") == "passed":
                            check(execution_path, observation is not None and observation_passed(observation, per_case=True), "execution")
                            check(execution_path, clear_result(record.get("actual")) and clear_result(record.get("evidence")), "execution")
                        check(execution_path, enum(record.get("status"), ("not_run", "passed", "failed", "blocked", "skipped")), "execution")
                        check(execution_path, timestamp(record.get("recorded_at")), "execution")
                        if record.get("status") == "not_run":
                            check(execution_path, all(record.get(key) is None for key in ("actual", "recorded_at", "evidence")), "execution")
                        else:
                            check(execution_path, text_value(record.get("actual")) and text_value(record.get("evidence")) and record.get("recorded_at") not in (None, time_placeholder), "execution")
                if item.get("status") == "completed":
                    if manifest is not None and manifest.get("commit_policy") == "task-local-commits":
                        check(execution_path, item.get("commit_sha") is not None and commit(item.get("commit_sha")), "execution")
                    check(execution_path, item.get("diff_review") == "passed", "execution")
                    check(execution_path, latest_tests_passed(tests), "execution")
                    command_records = item.get("commands")
                    check(execution_path, isinstance(command_records, list) and bool(command_records) and all(isinstance(command, dict) and command.get("result") != "not_run" for command in command_records), "execution")
                    if isinstance(command_records, list) and command_records and isinstance(command_records[-1], dict):
                        check(execution_path, observation_passed(command_records[-1]), "execution")
        commands(execution.get("cumulative_verification"), allow_observed=execution.get("status") != "not_started")
        check(execution_path, all(run_id in command_run_ids for run_id in test_run_ids), "execution")
        deviations = execution.get("deviations")
        check(execution_path, isinstance(deviations, list), "execution")
        if isinstance(deviations, list):
            for deviation in deviations:
                item = require_mapping_keys(execution_path, deviation, {"task_id", "original_step", "new_fact", "impact", "requires_reapproval", "resolution"}, "execution 欄位")
                if item is not None:
                    check(execution_path, type(item.get("requires_reapproval")) is bool, "execution")
                    check(execution_path, item.get("task_id") is None or identifier(item.get("task_id"), "S"), "execution")
                    check(execution_path, all(text_value(item.get(key)) for key in ("original_step", "new_fact", "impact", "resolution")), "execution")
        risks = execution.get("remaining_risks")
        check(execution_path, isinstance(risks, list) and all(text_value(risk) for risk in risks), "execution")
        if "ai_collaboration" in execution:
            ai_records = execution["ai_collaboration"]
            check(execution_path, isinstance(ai_records, list) and all(text_value(item) for item in ai_records), "execution")
        if execution.get("status") == "completed":
            if manifest is not None and manifest.get("commit_policy") == "final-local-commit":
                check(execution_path, execution.get("final_commit_sha") is not None and commit(execution.get("final_commit_sha")), "execution")
            check(execution_path, observed_time(execution.get("finished_at")) and execution.get("final_diff_review") == "passed", "execution")
            check(execution_path, isinstance(tasks, list) and bool(tasks) and all(isinstance(task, dict) and task.get("status") == "completed" for task in tasks), "execution")
            cumulative = execution.get("cumulative_verification")
            check(execution_path, latest_cumulative_passed(cumulative), "execution")


validate_plan_package_json()


validate_headings(
    skill_root / "assets" / "design-template.md",
    ["背景與為什麼", "做什麼", "架構與介面", "替代方案", "設計風險", "非目標"],
)
validate_headings(
    skill_root / "assets" / "delivery-template.md",
    ["狀態與來源", "目標與驗收", "範圍", "現況與證據", "交付風險", "文件處置", "最終驗收"],
)
validate_headings(
    skill_root / "assets" / "implementation-template.md",
    ["Global Constraints", "Final cumulative verification"],
)
implementation_template = skill_root / "assets" / "implementation-template.md"
if implementation_template.is_file() and not implementation_template.is_symlink():
    implementation_text = read_text(implementation_template)
    for expected in (
        "**Goal:**",
        "**Interfaces:**",
        "**Dependencies:**",
        "Expected: FAIL",
        "Expected: PASS",
    ):
        if expected not in implementation_text:
            add_error(implementation_template, "implementation 欄位")


validate_headings(
    skill_root / "assets" / "requirement-plan-template.md",
    [
        "基本資訊",
        "Provider 橋接",
        "需求來源與目標",
        "行為與驗收場景（僅適用時保留）",
        "範圍與非範圍",
        "現況與證據",
        "影響分析",
        "複用分析",
        "方案與決策",
        "風險",
        "檔案級實作計畫",
        "實作切片",
        "測試與驗證",
        "文件改動",
        "待確認事項",
        "變更紀錄",
        "實作與驗證結果",
    ],
)
validate_section_fields(
    skill_root / "assets" / "requirement-plan-template.md",
    "Provider 橋接",
    [
        "需求級工作流所有者",
        "階段能力執行者",
        "產物定位",
        "唯一可寫所有者",
        "完整性",
        "同步結果",
    ],
    "Provider 橋接欄位",
)
validate_section_fields(
    skill_root / "assets" / "requirement-plan-template.md",
    "實作切片",
    [
        "端到端可驗證成果",
        "Blocked by",
        "完成判準",
    ],
    "實作切片欄位",
)
validate_section_fields(
    skill_root / "assets" / "requirement-plan-template.md",
    "測試與驗證",
    [
        "測試 seam",
    ],
    "需求計畫測試 seam",
)
validate_headings(
    skill_root / "assets" / "ai-collaboration-section-template.md",
    [
        "AI 協作紀錄與成效",
    ],
)
validate_required_fields(
    skill_root / "assets" / "ai-collaboration-section-template.md",
    "AI 協作紀錄與成效",
    [
        "可驗證貢獻",
        "效率量化",
    ],
    [
        "需求規模",
        "協作範圍",
        "產出與驗證",
        "提前發現與避免返工",
        "人工決策與介入",
        "量化結論",
        "計量分段／ID",
        "計量範圍",
        "計量模式與資料來源",
        "計量覆蓋度",
        "階段級 PERT",
        "人工參考基準與鎖定時間",
        "基準指紋",
        "AI 協作參考耗時",
        "階段摘要",
        "參考節省工時",
        "參考工時節省比例",
        "可信度",
        "異常與混入工作",
        "歸因限制",
        "狀態清理結果",
    ],
    "AI 提效欄位",
)
ai_section_template = skill_root / "assets" / "ai-collaboration-section-template.md"
if ai_section_template.is_file() and not ai_section_template.is_symlink():
    template_text = markdown_without_fenced_code(read_text(ai_section_template))
    if "../references/reference-timing.md" not in template_text:
        add_error(ai_section_template, "參考計時連結")
validate_headings(
    skill_root / "assets" / "test-design-template.md",
    [
        "基本資訊／關聯",
        "Provider 橋接",
        "範圍與策略",
        "環境與依賴",
        "測試資料策略",
        "詳細情境",
        "目標自動化映射",
        "手動驗證與可選唯讀 SQL",
        "回歸",
        "交付測試清單",
        "執行證據索引",
        "設計限制與未覆蓋風險",
    ],
)
validate_section_fields(
    skill_root / "assets" / "test-design-template.md",
    "Provider 橋接",
    [
        "需求級工作流所有者",
        "階段能力執行者",
        "產物定位",
        "唯一可寫所有者",
        "完整性",
        "同步結果",
    ],
    "Provider 橋接欄位",
)
validate_section_fields(
    skill_root / "assets" / "test-design-template.md",
    "範圍與策略",
    [
        "測試 seam",
    ],
    "測試設計測試 seam",
)


language_terms = [
    "需求" + "计划",
    "测试" + "设计",
    "代码" + "审查",
    "实现" + "计划",
    "项" + "目",
    "仓" + "库",
    "文" + "档",
    "复用" + "分析",
    "风" + "险",
    "影响" + "分析",
    "场" + "景",
    "优先" + "级",
    "响应" + "时间",
]


def load_language_allowlist(path: Path) -> set[tuple[str, str]]:
    """Load relative-path and term pairs used only by the language rule."""
    allowed: set[tuple[str, str]] = set()
    if path.is_symlink() or not path.is_file():
        return allowed
    for index, raw_line in enumerate(read_text(path).splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "|" not in line:
            add_error(path, "語言 allowlist 格式", index)
            continue
        raw_relative, term = (part.strip() for part in line.split("|", 1))
        candidate = Path(os.path.abspath(root / raw_relative))
        try:
            normalized = candidate.relative_to(root).as_posix()
        except ValueError:
            add_error(path, "語言 allowlist 路徑", index)
            continue
        if not raw_relative or not term:
            add_error(path, "語言 allowlist 格式", index)
            continue
        current = root
        has_symlink = False
        for part in Path(normalized).parts:
            current = current / part
            if current.is_symlink():
                has_symlink = True
                break
        try:
            is_file = candidate.is_file()
        except OSError:
            is_file = False
        if has_symlink or not is_file:
            add_error(path, "語言 allowlist 路徑", index)
            continue
        allowed.add((normalized, term))
    return allowed


allowlist_path = root / ".publication-language-allowlist"
language_allowlist = load_language_allowlist(allowlist_path)

private_key_pattern = re.compile(
    "-----BEGIN " + r"(?:RSA |EC |OPENSSH |DSA )?" + "PRIVATE KEY-----",
    re.IGNORECASE,
)
assignment_pattern = re.compile(
    r"(?<![A-Za-z0-9_-])"
    r"(?P<assignment_key_quote>[\"'])?"
    r"(?:[A-Za-z0-9]+[_-])*"
    r"(?:key|api[_-]?(?:key|token)|access[_-]?token|auth[_-]?token|token|password|passwd|pwd|secret|client[_-]?secret)"
    r"(?(assignment_key_quote)(?P=assignment_key_quote))"
    r"(?![A-Za-z0-9_-])"
    r"\s*[:=]\s*[\"']?[^\s\"'`]{8,}",
    re.IGNORECASE,
)
github_pattern = re.compile(r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{20,}\b")
aws_pattern = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
email_pattern = re.compile(r"\b[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\b")
phone_pattern = re.compile(r"(?<!\d)09\d{2}[- ]?\d{3}[- ]?\d{3}(?!\d)")
url_pattern = re.compile(r"https?://[^\s<>()\]}'\"]+", re.IGNORECASE)
ipv4_pattern = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
home_path_patterns = [
    re.compile(r"/Users/[A-Za-z0-9._-]+(?:/|\b)"),
    re.compile(r"/home/[A-Za-z0-9._-]+(?:/|\b)"),
    re.compile(r"\bC:\\Users\\[A-Za-z0-9._-]+(?:\\|\b)", re.IGNORECASE),
]
placeholder_patterns = [
    re.compile("TO" + "DO:"),
    re.compile("TB" + "D:"),
    re.compile(r"\[" + "TO" + r"DO\]"),
    re.compile("REPLACE" + "_ME"),
]


def is_private_url(raw_url: str) -> bool:
    """Identify URLs that reveal local or private network locations."""
    try:
        hostname = (urlsplit(raw_url).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if hostname == "localhost" or hostname.endswith((".internal", ".local", ".corp")):
        return True
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return False
    return address.is_private or address.is_loopback or address.is_link_local


security_patterns = [
    ("私鑰", private_key_pattern),
    ("敏感賦值", assignment_pattern),
    ("GitHub 憑證", github_pattern),
    ("AWS 憑證", aws_pattern),
    ("Email", email_pattern),
    ("台灣手機", phone_pattern),
]

for path in files:
    text = read_text(path)
    rel = relative(path)
    if path != allowlist_path:
        for term in language_terms:
            if (rel, term) in language_allowlist:
                continue
            start = 0
            while True:
                offset = text.find(term, start)
                if offset < 0:
                    break
                add_error(path, "簡體常見詞", line_number(text, offset))
                start = offset + len(term)

    security_text = text
    placeholder_text = text
    asset_root = skill_root / "assets"
    try:
        path.relative_to(asset_root)
        placeholder_text = re.sub(r"\{\{INPUT:[^}\n]+\}\}", "", placeholder_text)
    except ValueError:
        pass

    for rule, pattern in security_patterns:
        for match in pattern.finditer(security_text):
            add_error(path, rule, line_number(security_text, match.start()))
    for match in url_pattern.finditer(security_text):
        if is_private_url(match.group(0)):
            add_error(path, "內部 URL", line_number(security_text, match.start()))
    for match in ipv4_pattern.finditer(security_text):
        try:
            address = ipaddress.ip_address(match.group(0))
        except ValueError:
            continue
        if address.is_private or address.is_loopback or address.is_link_local:
            add_error(path, "私有 IP", line_number(security_text, match.start()))
    for pattern in home_path_patterns:
        for match in pattern.finditer(security_text):
            add_error(path, "本機家目錄路徑", line_number(security_text, match.start()))
    for pattern in placeholder_patterns:
        for match in pattern.finditer(placeholder_text):
            add_error(path, "開發占位符", line_number(placeholder_text, match.start()))


if errors:
    for path, rule, line in sorted(errors, key=lambda item: (item[0], item[2] or 0, item[1])):
        suffix = f":{line}" if line is not None else ""
        print(f"錯誤：{path}{suffix} [{rule}]")
    sys.exit(1)

print("通過：發布檢查 PASS")
PY
