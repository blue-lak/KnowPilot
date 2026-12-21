# KnowPilot

> 企业知识库 RAG + 工单 Agent 平台：让 AI 基于企业文档给出**有出处**的回答，并能调用业务工具**把事办完**。

![Status](https://img.shields.io/badge/status-building-yellow)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

## 这个项目解决什么问题

企业知识散落在 PDF、Word、Markdown 和网页里，员工找制度、客服找口径靠人问人；通用聊天机器人接入了大模型，却不知道私有知识、答错无法溯源、只会“说”不会“做”。

KnowPilot 把这几件事串成闭环：

- **可检索**：文档异步接入 → 统一解析 → 结构感知切分 → 混合检索（BM25 + 向量 + RRF）→ 重排
- **可信**：回答强制引用，能回到文档名、页码与原文片段；无依据时拒答
- **能办事**：Function Calling Agent 调用查订单、建工单、转人工等工具，带护栏与人工接管
- **可证明**：自建黄金评测集，检索与答案指标可回归，CI 门禁拦截效果回退
- **可交付**：多租户隔离、全链路 Trace、Token 成本统计、Docker 一键部署

## 系统架构

```mermaid
flowchart LR
    U[用户 / 管理台] --> API[FastAPI 接入层]
    API --> R[混合检索<br/>BM25 + 向量 + RRF]
    R --> RR[重排 Rerank]
    RR --> G[生成与引用<br/>SSE 流式]
    G --> A[Agent 运行时<br/>工具调用 + 护栏]
    A --> T[业务工具<br/>查订单 / 建工单 / 转人工]
    D[文档接入管道] --> KB[(PostgreSQL + pgvector<br/>chunks / 向量 / 全文索引)]
    KB --> R
    T --> DB[(模拟业务库)]
    G -. 采样评估 .-> E[评测与可观测<br/>Recall@5 · 忠实度 · Trace · 成本]
```

## 技术栈

| 层次 | 选型 | 说明 |
|---|---|---|
| 语言与框架 | Python 3.12 · FastAPI · Pydantic v2 | 异步原生，OpenAPI 自动文档 |
| 数据存储 | PostgreSQL 16 + pgvector | 业务表、元数据与向量一套库 |
| 队列与缓存 | Redis 7 + arq | 异步文档管道、缓存与限流 |
| 检索 | BM25（jieba + PG 全文索引）+ 向量 + RRF + Rerank | 关键词与语义互补 |
| LLM | OpenAI 兼容接口 + Provider 抽象 | DeepSeek / Qwen 等可切换 |
| 前端 | React + Vite | 流式聊天 + 引用面板 + 管理台 |
| 质量与部署 | pytest · ruff · Docker Compose · GitHub Actions | 测试、检查、CI/CD |

## 路线图

- [x] **M0 工程地基**：仓库、Docker Compose、FastAPI 骨架、`/health` 真实依赖探测、测试与 CI
- [ ] **M1 文档接入管道**：上传、解析、统一文档模型、切分、向量化、异步任务与状态机
- [ ] **M2 检索与问答**：混合检索、重排、引用溯源、SSE 流式、拒答
- [ ] **M3 评测体系**：黄金集、检索与答案指标、配置对比、CI 回归门禁
- [ ] **M4 Agent**：工具注册、Function Calling 循环、查单/建单/转人工、护栏与人工接管
- [ ] **M5 可观测性与成本**：全链路 Trace、Token / 延迟 / 成本统计、语义缓存、限流
- [ ] **M6 多租户与安全**：JWT、租户隔离、文档 ACL、间接提示注入防护、审计日志
- [ ] **M7 前端与部署**：聊天页、管理台、Docker 镜像、公网部署、压测
- [ ] **M8 求职转化**：README、架构图、演示视频、简历 STAR 描述、面试追问演练

详细立项信息见 [项目立项书](docs/project-charter.md)。

## 里程碑技术文档

每完成一个里程碑沉淀一份技术文档：做了什么、为什么这么做、技术栈工作原理、优劣势、踩坑与面试要点。

- [M0 工程地基：Docker 化依赖、FastAPI 骨架、真实健康检查与 CI](docs/milestones/M0-foundations.md)

## 目录结构（规划）

```text
knowpilot/
├── app/                 # FastAPI 应用
│   ├── api/             # 路由
│   ├── core/            # 配置、安全、日志
│   ├── models/          # SQLAlchemy 模型
│   ├── services/        # 文档管道、检索、生成、Agent
│   └── workers/         # arq 异步任务
├── data/
│   ├── corpus/          # 自建模拟企业语料 + 公开文档
│   └── eval/            # 黄金评测集
├── docs/                # 立项书、ADR、架构说明
├── scripts/             # 造数、评测、压测脚本
├── tests/               # 单元与集成测试
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

## 本地运行

> M0 完成后补充：环境要求、启动 Postgres / Redis、运行 `/health` 与测试。

## 状态

项目处于 **M0 工程地基** 阶段，按路线图逐步推进。所有量化指标为目标值，待 M3 评测基线建立后回填实测数据。

## License

[MIT](LICENSE)
