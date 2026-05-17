## Why

当前项目缺乏一份完整的项目设计文档，新开发者难以快速理解系统架构和实现细节。现有的 `IMPLEMENTATION.md` 和 `EXECUTION_FLOW.md` 虽然提供了部分信息，但内容分散、不够系统化，且缺少数据库设计、配置系统、扩展性设计等关键内容。

创建一份全面的项目设计文档 `claude-trade-design.md`，将帮助：
- 新开发者快速上手，理解系统全貌
- 作为架构决策的参考文档
- 指导后续功能扩展和维护

## What Changes

- 新增 `claude-trade-design.md` 项目设计文档，包含：
  - 项目概述（背景、目标、技术栈）
  - 系统架构（整体架构图、模块划分、数据流）
  - 核心模块详细设计（7个模块的类图、接口、关键实现）
  - 交易算法详解（价格监控、机会发现、收益率计算、执行流程）
  - 数据库设计（ER图、表结构、索引设计）
  - 配置系统（配置文件结构、密钥管理、参数说明）
  - 异常处理（错误类型、处理策略、重连机制）
  - 扩展性设计（新增交易所、通知渠道、策略）
  - 部署与运维（环境要求、部署步骤、监控日志）

## Capabilities

### New Capabilities
- `project-documentation`: 完整的项目设计文档，涵盖架构、模块、算法、数据库、配置、部署等各方面

### Modified Capabilities
<!-- 无现有能力需要修改 -->

## Impact

- **新增文件**: `claude-trade-design.md`（约 1000+ 行 Markdown 文档）
- **参考来源**: 现有源代码、`IMPLEMENTATION.md`、`EXECUTION_FLOW.md`、`CLAUDE.md`
- **受益者**: 新开发者、维护人员、架构决策者
