# AGENTS.md — Agent 指令入口

> 本文件只保存项目入口、标准生命周期和不可违反的约束。详细说明见 `docs/harness-guide.md`；业务专题规则按需放在 `rules/`。

## 项目概览

在这里用 2～5 行说明项目用途、技术栈、目录结构和关键外部依赖。目标项目可以使用任意语言；不要把历史记录塞进本文件。

## 标准命令

Windows：

```powershell
py -3 scripts/harness.py doctor
py -3 scripts/harness.py status
bash init.sh
```

macOS/Linux：

```bash
python3 scripts/harness.py doctor
python3 scripts/harness.py status
bash init.sh
```

## 工作流程

1. 完整阅读本文件和任务相关专题规则。
2. 运行 `harness.py doctor`，确认项目身份、绝对路径、解释器和活动功能。
3. 运行 `bash init.sh` 检查基线；失败时先修基线。
4. 一次只保留一个 `in-progress` 功能。
5. 运行 `harness.py start`，声明目标、范围、排除项和必需检查。
6. 只修改当前会话范围内的文件。
7. 更新功能状态、progress、handoff 和当日日志。
8. 完成时运行 `harness.py close`；未完成时运行 `abort --reason`。

## 状态职责

- `.harness/project.json`：项目身份、受管路径、工具链探测和任意技术栈检查命令。
- `feature_list.json`：功能状态唯一权威来源。
- `.harness/session.json`：当前会话合同和内容基线。
- `progress.md`：用户可读状态摘要，不是第二份功能状态源。
- `session-handoff.md`：状态头、决策原因、风险和下一步。
- `logs/YYYY-MM-DD.md`：追加式历史记录。

## Definition of Done

- 目标行为已实现。
- `feature_list.json` 中的验证命令实际执行成功。
- `bash init.sh` 完整全绿。
- 当日日志提及本轮所有受管文件变化。
- progress 与 handoff 状态行和功能清单一致。
- 标准启动路径仍然可用。

## 硬约束

1. 不凭代码外观或主观判断宣布完成，必须提供执行证据。
2. 不静默覆盖 active 会话；先 close 或 abort。
3. 不通过 touch 文件、改时间戳或删除测试绕过门禁。
4. 不擅自执行 reset、clean、强制推送等破坏性 Git 操作。
5. 不覆盖或删除无法确认归属的用户改动。
6. 不在 Harness 脚本中隐藏删除、提交或网络写操作。
7. 不把平台 A 的验证证据写成平台 B 已通过。
8. 不将聊天记录作为唯一项目状态来源。

## 专题路由

- Harness 结构与错误码：`docs/harness-guide.md`
- 项目特有规则：在 `rules/` 新建短小专题文档，并在此注明何时读取。
