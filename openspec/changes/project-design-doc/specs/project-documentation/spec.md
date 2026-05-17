## ADDED Requirements

### Requirement: 项目设计文档完整性

项目设计文档 `claude-trade-design.md` SHALL 包含以下章节：
- 项目概述（背景、目标、技术栈）
- 系统架构（整体架构图、模块划分、数据流图）
- 核心模块设计（7个模块的详细设计）
- 交易算法详解（价格监控、机会发现、收益率计算、执行流程）
- 数据库设计（ER图、表结构、索引设计）
- 配置系统（配置文件结构、密钥管理、参数说明）
- 异常处理（错误类型、处理策略、重连机制）
- 扩展性设计（新增交易所、通知渠道、策略）
- 部署与运维（环境要求、部署步骤、监控日志）

#### Scenario: 新开发者阅读文档后能理解系统架构
- **WHEN** 新开发者阅读 `claude-trade-design.md`
- **THEN** 开发者能理解系统的整体架构、核心模块职责、数据流向

#### Scenario: 文档包含所有核心模块的详细设计
- **WHEN** 查阅文档的核心模块设计章节
- **THEN** 每个模块（config、exchanges、arbitrage、executor、risk、db、notify）都有类图、关键接口、实现细节说明

### Requirement: 文档图表可读性

文档中的架构图和流程图 SHALL 使用 ASCII 图表或 Mermaid 语法，确保在纯文本和图形渲染环境下均可阅读。

#### Scenario: ASCII 图表在终端中可读
- **WHEN** 在终端或纯文本编辑器中查看文档
- **THEN** ASCII 图表清晰可读，结构完整

#### Scenario: Mermaid 图表可渲染
- **WHEN** 在支持 Mermaid 的环境中查看文档
- **THEN** Mermaid 图表正确渲染为可视化图形

### Requirement: 文档与源码关联

文档 SHALL 标注关键代码片段的源文件路径和行号，便于读者定位和验证。

#### Scenario: 代码示例标注源码位置
- **WHEN** 文档引用代码示例
- **THEN** 示例旁标注文件路径（如 `src/exchanges.py:25-58`）

### Requirement: 数据库设计完整性

数据库设计章节 SHALL 包含：
- ER 图展示表关系
- 每张表的字段定义、类型、约束、注释
- 索引设计及其用途说明

#### Scenario: 读者能理解数据库结构
- **WHEN** 查阅数据库设计章节
- **THEN** 读者能理解 TradeRecord 和 OrderRecord 两张表的结构、字段含义、索引用途

### Requirement: 配置参数说明完整

配置系统章节 SHALL 包含所有配置参数的说明：
- 参数名称、类型、默认值
- 参数用途和影响
- 调整建议

#### Scenario: 读者能正确配置系统
- **WHEN** 查阅配置系统章节
- **THEN** 读者能理解每个配置参数的作用，并正确调整参数值

### Requirement: 扩展性设计指导

扩展性设计章节 SHALL 提供以下扩展场景的实现指导：
- 新增交易所支持
- 新增通知渠道（钉钉、Telegram 等）
- 新增套利策略

#### Scenario: 读者能新增交易所支持
- **WHEN** 查阅扩展性设计章节
- **THEN** 读者能按照指导新增一个交易所的配置和连接