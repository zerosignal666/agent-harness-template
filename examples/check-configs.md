# 常见技术栈检查配置

将需要的条目复制到 `.harness/project.json` 的 `checks` 数组。命令采用参数数组；Windows 专用脚本可用 `gradlew.bat`，macOS/Linux 使用 `./gradlew`。

## JavaScript / TypeScript

```json
[
  {"name": "lint", "command": ["npm", "run", "lint"], "env": {}},
  {"name": "test", "command": ["npm", "test", "--", "--runInBand"], "env": {}},
  {"name": "build", "command": ["npm", "run", "build"], "env": {}}
]
```

## Rust

```json
[
  {"name": "fmt", "command": ["cargo", "fmt", "--", "--check"], "env": {}},
  {"name": "clippy", "command": ["cargo", "clippy", "--", "-D", "warnings"], "env": {}},
  {"name": "test", "command": ["cargo", "test"], "env": {}}
]
```

## Go

```json
[
  {"name": "vet", "command": ["go", "vet", "./..."], "env": {}},
  {"name": "test", "command": ["go", "test", "./..."], "env": {}}
]
```

## .NET / C#

```json
[
  {"name": "restore", "command": ["dotnet", "restore"], "env": {}},
  {"name": "build", "command": ["dotnet", "build", "--no-restore"], "env": {}},
  {"name": "test", "command": ["dotnet", "test", "--no-build"], "env": {}}
]
```

## Java / Gradle

```json
[
  {"name": "test", "command": ["gradlew.bat", "test"], "env": {}},
  {"name": "build", "command": ["gradlew.bat", "build"], "env": {}}
]
```

## Python

```json
[
  {"name": "lint", "command": ["ruff", "check", "."], "env": {}},
  {"name": "test", "command": ["{harness_python}", "-m", "pytest", "-q"], "env": {}}
]
```

## 混合仓库

同一数组可以同时包含前端、后端、桌面端和打包检查。根据功能范围决定强制层级，不要用最快的一小部分测试代替完整系统验证。
