"""提供配置驱动的跨平台 Agent Harness 生命周期。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8", line_buffering=True)

ROOT = Path(__file__).resolve().parents[1]
HARNESS_DIR = ROOT / ".harness"
PROJECT_FILE = HARNESS_DIR / "project.json"
SESSION_FILE = HARNESS_DIR / "session.json"
VERIFICATION_FILE = HARNESS_DIR / "verification-summary.json"
VALID_STATUSES = {"not-started", "in-progress", "blocked", "done"}
REQUIRED_FILES = (
    "AGENTS.md", "feature_list.json", "feature_list.schema.json",
    "progress.md", "session-handoff.md", "init.sh", ".harness/project.json",
)


class HarnessError(RuntimeError):
    """表示带修复指导的 Harness 门禁错误。"""


def fail(code: str, message: str, fix: str) -> None:
    raise HarnessError(f"{code}: {message}\n修复方法：{fix}")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail("H101", f"缺少 {path.relative_to(ROOT)}", "恢复文件后重新运行 doctor。")
    except json.JSONDecodeError as exc:
        fail("H102", f"{path.name} 不是有效 JSON（{exc}）", "修复 JSON 语法后重新运行。")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def validate_schema(instance: Any, schema: dict[str, Any], location: str = "$") -> None:
    """执行模板 Schema 用到的 Draft-07 子集，无需额外依赖。"""
    expected = schema.get("type")
    type_map = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float)}
    if expected in type_map and not isinstance(instance, type_map[expected]):
        fail("H120", f"{location} 应为 {expected}", "按 feature_list.schema.json 修正字段类型。")
    if "enum" in schema and instance not in schema["enum"]:
        fail("H121", f"{location} 的值 {instance!r} 不在允许范围", "使用 Schema enum 中的值。")
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            fail("H122", f"{location} 不得为空", "填写明确内容。")
        if "pattern" in schema and not re.fullmatch(schema["pattern"], instance):
            fail("H123", f"{location} 格式无效：{instance!r}", "按 Schema pattern 修正。")
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            fail("H124", f"{location} 至少需要 {schema['minItems']} 项", "补充至少一项。")
        for index, item in enumerate(instance):
            validate_schema(item, schema.get("items", {}), f"{location}[{index}]")
    if isinstance(instance, dict):
        properties = schema.get("properties", {})
        missing = [key for key in schema.get("required", []) if key not in instance]
        if missing:
            fail("H125", f"{location} 缺少字段：{', '.join(missing)}", "按 Schema 补齐字段。")
        if schema.get("additionalProperties") is False:
            extras = sorted(set(instance) - set(properties))
            if extras:
                fail("H126", f"{location} 含未声明字段：{', '.join(extras)}", "删除字段或先更新 Schema。")
        for key, value in instance.items():
            if key in properties:
                validate_schema(value, properties[key], f"{location}.{key}")


def validate_project() -> dict[str, Any]:
    project = load_json(PROJECT_FILE)
    required = {
        "project_id", "edition", "harness_version", "template_mode",
        "environment_checks", "managed", "checks",
    }
    missing = required - set(project) if isinstance(project, dict) else required
    if missing:
        fail("H103", f"project.json 缺少：{', '.join(sorted(missing))}", "按 README 补齐项目配置。")
    if project["project_id"] != ROOT.name:
        fail(
            "H104",
            f"项目身份 {project['project_id']!r} 与目录 {ROOT.name!r} 不一致",
            "运行 harness.py configure，或确认打开了正确仓库。",
        )
    managed = project["managed"]
    managed_keys = ("root_files", "directories", "suffixes", "exclude_directories")
    if not isinstance(managed, dict) or not all(key in managed for key in managed_keys):
        fail("H105", "managed 配置不完整", "补齐 root_files、directories、suffixes、exclude_directories。")
    if not isinstance(project["environment_checks"], list):
        fail("H106", "environment_checks 必须是数组", "使用参数数组声明工具链探测命令。")
    for index, probe in enumerate(project["environment_checks"]):
        if not isinstance(probe, dict) or not probe.get("name") or not isinstance(probe.get("command"), list):
            fail("H107", f"environment_checks[{index}] 格式无效", "每项提供 name、command 和 optional。")
    if not isinstance(project["checks"], list) or not project["checks"]:
        fail("H108", "checks 必须是非空数组", "至少保留 harness-self-test，并为真实项目添加检查。")
    for index, check in enumerate(project["checks"]):
        if not isinstance(check, dict) or not check.get("name") or not isinstance(check.get("command"), list):
            fail("H109", f"checks[{index}] 格式无效", "每项提供 name、command 参数数组和可选 env。")
        if not check["command"] or not all(isinstance(item, str) and item for item in check["command"]):
            fail("H110", f"checks[{index}].command 无效", "使用非空字符串参数数组，不要使用 shell 命令字符串。")
    if not project["template_mode"] and all(item.get("name") == "harness-self-test" for item in project["checks"]):
        fail("H111", "已关闭 template_mode，但没有项目级检查", "添加构建、测试、lint、冒烟或打包检查。")
    return project


def validate_features() -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    schema = load_json(ROOT / "feature_list.schema.json")
    document = load_json(ROOT / "feature_list.json")
    validate_schema(document, schema)
    features = document["features"]
    by_id: dict[str, dict[str, Any]] = {}
    for feature in features:
        feature_id = feature["id"]
        if feature_id in by_id:
            fail("H131", f"重复 feature id：{feature_id}", "为每项使用唯一 ID。")
        if feature["status"] not in VALID_STATUSES:
            fail("H132", f"{feature_id} 状态无效", "使用 Schema 声明的状态。")
        if feature["status"] == "done" and not feature["evidence"].strip():
            fail("H133", f"{feature_id} 已完成但 evidence 为空", "记录实际命令和结果。")
        if feature["status"] != "done" and not feature.get("verification"):
            fail("H134", f"{feature_id} 未完成但没有 verification", "添加可执行完成判据。")
        by_id[feature_id] = feature
    for feature_id, feature in by_id.items():
        for dependency in feature["dependencies"]:
            if dependency not in by_id:
                fail("H135", f"{feature_id} 引用了不存在的依赖 {dependency}", "修正依赖 ID。")
            if dependency == feature_id:
                fail("H136", f"{feature_id} 不能依赖自身", "删除自依赖。")
        if feature["status"] == "in-progress":
            unfinished = [item for item in feature["dependencies"] if by_id[item]["status"] != "done"]
            if unfinished:
                fail("H137", f"{feature_id} 依赖尚未完成：{', '.join(unfinished)}", "先完成依赖。")
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(feature_id: str) -> None:
        if feature_id in visiting:
            fail("H138", f"feature 依赖存在环：{feature_id}", "移除循环依赖。")
        if feature_id in visited:
            return
        visiting.add(feature_id)
        for dependency in by_id[feature_id]["dependencies"]:
            visit(dependency)
        visiting.remove(feature_id)
        visited.add(feature_id)

    for feature_id in by_id:
        visit(feature_id)
    active = [feature for feature in features if feature["status"] == "in-progress"]
    if len(active) != 1:
        fail("H139", f"必须恰好有一个 in-progress feature，当前为 {len(active)} 个", "只保留本轮功能为 in-progress。")
    return by_id, active[0]


def parse_state_line(path: Path) -> tuple[str, str, str]:
    text = path.read_text(encoding="utf-8")
    match = re.search(
        r"\*\*Last Updated:\*\*\s*(\d{4}-\d{2}-\d{2})\s+"
        r"\*\*Active Feature:\*\*\s*(feat-\d+).*?[（(]([^）)]+)[）)]",
        text,
    )
    if not match:
        fail("H140", f"{path.name} 缺少机器可读状态行", "补充 Last Updated / Active Feature / status。")
    return match.groups()


def validate_state() -> tuple[dict[str, Any], dict[str, Any]]:
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).is_file()]
    if missing:
        fail("H100", f"缺少必需文件：{', '.join(missing)}", "恢复文件后运行 doctor。")
    project = validate_project()
    features, active = validate_features()
    for path in (ROOT / "progress.md", ROOT / "session-handoff.md"):
        updated, feature_id, status = parse_state_line(path)
        try:
            updated_date = date.fromisoformat(updated)
        except ValueError:
            fail("H141", f"{path.name} 日期无效：{updated}", "使用 YYYY-MM-DD 日期。")
        if updated_date > date.today():
            fail("H142", f"{path.name} 日期位于未来：{updated}", "使用当前本地日期。")
        if feature_id not in features:
            fail("H143", f"{path.name} 引用了不存在的 {feature_id}", "同步 feature_list.json。")
        if feature_id != active["id"] or status != active["status"]:
            fail(
                "H144",
                f"{path.name} 为 {feature_id}/{status}，权威状态为 {active['id']}/{active['status']}",
                "运行 status 定位后同步状态行。",
            )
    if SESSION_FILE.exists():
        session = load_json(SESSION_FILE)
        if session.get("project_id") != project["project_id"]:
            fail("H145", "session.json 属于另一项目", "删除错误会话并在正确仓库运行 start。")
        if session.get("status") == "active" and session.get("feature_id") != active["id"]:
            fail("H146", "active session 与活动功能不一致", "先 close/abort，再切换功能。")
    return project, active


def is_excluded(path: Path, excluded: list[str]) -> bool:
    relative = path.relative_to(ROOT).as_posix()
    for item in excluded:
        normalized = item.strip("/")
        if "/" not in normalized and normalized in path.relative_to(ROOT).parts:
            return True
        if relative == normalized or relative.startswith(normalized + "/"):
            return True
    return False


def managed_files(project: dict[str, Any] | None = None) -> list[Path]:
    project = project or validate_project()
    managed = project["managed"]
    suffixes = set(managed["suffixes"])
    excluded = managed["exclude_directories"]
    files: set[Path] = set()
    for name in managed["root_files"]:
        path = ROOT / name
        if path.is_file() and not is_excluded(path, excluded):
            files.add(path)
    for directory in managed["directories"]:
        base = ROOT / directory
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.is_file() and not is_excluded(path, excluded) and (not suffixes or path.suffix in suffixes):
                files.add(path)
    return sorted(files)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(project: dict[str, Any] | None = None) -> dict[str, str]:
    return {path.relative_to(ROOT).as_posix(): file_hash(path) for path in managed_files(project)}


def tree_digest(files: dict[str, str] | None = None) -> str:
    files = files or snapshot()
    serialized = "\n".join(f"{name}\0{digest}" for name, digest in sorted(files.items()))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def expand_command(command: list[str]) -> list[str]:
    replacements = {"{harness_python}": sys.executable, "{root}": str(ROOT)}
    return [replacements.get(item, item.replace("{root}", str(ROOT))) for item in command]


def run_command(label: str, command: list[str], env: dict[str, str] | None = None, optional: bool = False) -> bool:
    command = expand_command(command)
    print(f"\n=== {label} ===")
    print(f"$ {subprocess.list2cmdline(command)}")
    try:
        result = subprocess.run(command, cwd=ROOT, env={**os.environ, **(env or {})}, check=False)
    except FileNotFoundError:
        if optional:
            print(f"WARN 可选工具不可用：{command[0]}")
            return False
        fail("H201", f"找不到可执行程序：{command[0]}", "安装工具或修正 project.json 中的命令。")
    if result.returncode:
        if optional:
            print(f"WARN 可选检查 {label} 退出码 {result.returncode}")
            return False
        fail("H300", f"{label} 失败，退出码 {result.returncode}", "直接重跑上方命令并修复首个错误。")
    return True


def validate_environment(project: dict[str, Any]) -> None:
    for probe in project["environment_checks"]:
        run_command(
            f"environment:{probe['name']}",
            probe["command"],
            probe.get("env"),
            bool(probe.get("optional", False)),
        )


def command_configure(args: argparse.Namespace) -> None:
    project = load_json(PROJECT_FILE)
    requested = args.project_id or ROOT.name
    if requested != ROOT.name:
        fail("H112", f"project_id {requested!r} 与目录 {ROOT.name!r} 不同", "重命名目录或省略 --project-id。")
    project["project_id"] = requested
    project["edition"] = args.edition
    write_json(PROJECT_FILE, project)
    print(f"OK 已配置项目身份：{requested} / {args.edition}")


def command_doctor(_: argparse.Namespace) -> None:
    project, active = validate_state()
    validate_environment(project)
    print(f"OK Project: {project['project_id']} ({project['edition']})")
    print(f"OK Root: {ROOT}")
    print(f"OK Harness runtime: Python {sys.version.split()[0]}")
    print(f"OK Target stack: configuration-driven (template_mode={project['template_mode']})")
    print(f"OK Active feature: {active['id']} {active['name']}")


def command_start(args: argparse.Namespace) -> None:
    project, active = validate_state()
    if SESSION_FILE.exists() and load_json(SESSION_FILE).get("status") == "active":
        fail("H211", "已有活动会话，不能静默覆盖内容基线", "先 close，或用 abort --reason 记录阻塞。")
    if args.feature != active["id"]:
        fail("H210", f"请求启动 {args.feature}，但活动功能是 {active['id']}", "先明确切换 feature 状态。")
    current = snapshot(project)
    session = {
        "project_id": project["project_id"],
        "feature_id": active["id"],
        "status": "active",
        "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": args.goal,
        "in_scope": args.in_scope,
        "out_of_scope": args.out_of_scope,
        "required_checks": args.required_check,
        "baseline_digest": tree_digest(current),
        "baseline_files": current,
    }
    write_json(SESSION_FILE, session)
    print(f"OK 已启动 {active['id']}，基线包含 {len(current)} 个受管文件")


def changed_since_session(project: dict[str, Any] | None = None) -> list[str]:
    if not SESSION_FILE.exists():
        fail("H220", "缺少 .harness/session.json", "开始工作前运行 start。")
    session = load_json(SESSION_FILE)
    baseline = session.get("baseline_files")
    if not isinstance(baseline, dict):
        fail("H221", "session.json 没有文件基线", "重新运行 start 建立内容基线。")
    current = snapshot(project)
    return sorted(name for name in set(baseline) | set(current) if baseline.get(name) != current.get(name))


def command_records(_: argparse.Namespace) -> None:
    project = validate_project()
    changed = changed_since_session(project)
    if not changed:
        print("OK Records: 本轮没有受管文件变化")
        return
    today = date.today().isoformat()
    log_path = ROOT / "logs" / f"{today}.md"
    if not log_path.is_file():
        fail("H222", f"本轮有 {len(changed)} 个受管文件变化，但缺少 {log_path.relative_to(ROOT)}", "创建当日日志。")
    log_text = log_path.read_text(encoding="utf-8")
    missing = [name for name in changed if Path(name).name not in log_text]
    if missing:
        fail("H223", f"当日日志未提及：{', '.join(missing)}", "在日志中说明每个本轮变更文件。")
    progress_date, _, _ = parse_state_line(ROOT / "progress.md")
    handoff_date, _, _ = parse_state_line(ROOT / "session-handoff.md")
    if progress_date != today or handoff_date != today:
        fail("H224", "progress.md 或 session-handoff.md 不是今天的状态", "同步状态行和本轮内容。")
    print(f"OK Records: {len(changed)} 个本轮变更均已记录")


def perform_checks() -> dict[str, Any]:
    project, active = validate_state()
    validate_environment(project)
    checks: list[dict[str, str]] = []
    for check in project["checks"]:
        run_command(check["name"], check["command"], check.get("env"))
        checks.append({"name": check["name"], "result": "passed"})
    command_records(argparse.Namespace())
    checks.append({"name": "records", "result": "passed"})
    summary = {
        "project_id": project["project_id"],
        "feature_id": active["id"],
        "verified_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "tree_digest": tree_digest(snapshot(project)),
        "platform": sys.platform,
        "harness_runtime": f"Python {sys.version.split()[0]}",
        "checks": checks,
    }
    write_json(VERIFICATION_FILE, summary)
    return summary


def command_check(_: argparse.Namespace) -> None:
    project, active = validate_state()
    print(f"=== Harness v2: {project['project_id']} / {project['edition']} ===")
    print(f"Root: {ROOT}")
    print(f"Active: {active['id']} {active['name']}")
    if project["template_mode"]:
        print("WARN template_mode=true：当前只验证 Harness 自身，不代表目标项目已配置完整门禁")
    summary = perform_checks()
    print(f"\nOK Verification complete: {summary['tree_digest'][:12]}")


def command_status(_: argparse.Namespace) -> None:
    project, active = validate_state()
    current_digest = tree_digest(snapshot(project))
    verification = load_json(VERIFICATION_FILE) if VERIFICATION_FILE.exists() else None
    fresh = bool(verification and verification.get("tree_digest") == current_digest)
    session = load_json(SESSION_FILE) if SESSION_FILE.exists() else None
    print(f"Project: {project['project_id']} ({project['edition']})")
    print(f"Root: {ROOT}")
    print(f"Template mode: {project['template_mode']}")
    print(f"Active: {active['id']} {active['name']} [{active['status']}]")
    print(f"Session: {session.get('status')} ({session.get('feature_id')})" if session else "Session: missing")
    print(f"Verification: {'fresh' if fresh else 'missing or stale'}")
    if session and session.get("status") == "active":
        print(f"Changed since session start: {len(changed_since_session(project))}")


def command_close(_: argparse.Namespace) -> None:
    summary = perform_checks()
    session = load_json(SESSION_FILE)
    session["status"] = "closed"
    session["closed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    session["verification_digest"] = summary["tree_digest"]
    write_json(SESSION_FILE, session)
    print("OK 会话已在完整验证后关闭")


def command_abort(args: argparse.Namespace) -> None:
    if not SESSION_FILE.exists():
        fail("H230", "没有可中止的会话", "无需操作，或先运行 start。")
    session = load_json(SESSION_FILE)
    session["status"] = "blocked"
    session["blocked_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    session["reason"] = args.reason
    write_json(SESSION_FILE, session)
    print("OK 已记录阻塞原因；功能未被标记为完成")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="通用 Agent Harness v2")
    subparsers = parser.add_subparsers(dest="command", required=True)
    configure = subparsers.add_parser("configure")
    configure.add_argument("--project-id")
    configure.add_argument("--edition", default="main")
    configure.set_defaults(handler=command_configure)
    for name, handler in (
        ("doctor", command_doctor), ("status", command_status),
        ("check", command_check), ("records", command_records),
        ("close", command_close),
    ):
        command = subparsers.add_parser(name)
        command.set_defaults(handler=handler)
    start = subparsers.add_parser("start")
    start.add_argument("--feature", required=True)
    start.add_argument("--goal", required=True)
    start.add_argument("--in-scope", action="append", default=[])
    start.add_argument("--out-of-scope", action="append", default=[])
    start.add_argument("--required-check", action="append", default=[])
    start.set_defaults(handler=command_start)
    abort = subparsers.add_parser("abort")
    abort.add_argument("--reason", required=True)
    abort.set_defaults(handler=command_abort)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        args.handler(args)
    except HarnessError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
