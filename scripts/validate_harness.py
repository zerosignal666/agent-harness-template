"""兼容入口：验证项目身份、功能图和交接状态。"""

from harness import HarnessError, validate_state


def main() -> int:
    try:
        project, active = validate_state()
    except HarnessError as exc:
        print(f"ERROR {exc}")
        return 1
    print(f"OK {project['project_id']} / {active['id']} / {active['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
