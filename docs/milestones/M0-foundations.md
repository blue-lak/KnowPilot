# M0 技术文档：工程地基（Foundations）

> 项目：KnowPilot · 里程碑：M0 · 完成日期：2026-12-21 · 对应 issue：[#1](https://github.com/blue-lak/KnowPilot/issues/1)
>
> 文档约定：每完成一个里程碑输出一份技术文档，固定回答四件事——**做了什么、为什么这么做、技术栈工作原理、优劣势与踩坑**。

## 0. 一页速览

M0 没有写任何业务功能，目标只有一个：**搭出一个可运行、可测试、可提交、可回滚的最小工程基线**，让后面 M1–M8 的每个功能都有地方放、有办法验证。

本阶段交付：

| 交付物 | 内容 |
|---|---|
| 本地依赖编排 | `docker-compose.yml`：PostgreSQL 16 + pgvector、Redis 7，均带 healthcheck 与命名卷 |
| 应用骨架 | `app/main.py`、`app/core/config.py`、`app/api/health.py` |
| 真实健康检查 | `GET /health` 真实探测 Postgres 与 Redis，带 2 秒超时，失败返回 503 |
| 配置管理 | `.env` + `.env.example` + pydantic-settings，密钥不入库 |
| 测试与规范 | pytest（2 个用例）、ruff（静态检查 + 格式化） |
| CI | GitHub Actions：临时起 pgvector 与 Redis，跑 ruff + pytest |
| 工程约定 | `.gitignore`、`.gitattributes`（LF 换行）、MIT LICENSE、README、项目章程 |

验收结果：容器双 healthy、`/health` 200/503 两条路径均验证、`2 passed`、`ruff All checks passed!`、CI `success`（[run 50651878137](https://github.com/blue-lak/KnowPilot/actions/runs/50651878137)）。

## 1. 本里程碑做了什么

### 1.1 目录结构（M0 结束时）

```text
knowpilot/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 应用入口，挂载路由
│   ├── api/
│   │   ├── __init__.py
│   │   └── health.py        # GET /health：真实探测 Postgres 与 Redis
│   └── core/
│       ├── __init__.py
│       └── config.py        # Settings：读取 .env，拼出连接串
├── tests/
│   ├── conftest.py          # Windows 事件循环策略修正
│   └── test_health.py       # 正常 200 + Redis 故障 503 两个用例
├── docs/
│   ├── project-charter.md   # 项目立项书
│   └── milestones/
│       └── M0-foundations.md  # 本文档
├── .github/workflows/ci.yml # GitHub Actions CI
├── .env.example             # 配置模板（入库）
├── .env                     # 本地真实配置（被忽略，不入库）
├── .gitattributes           # 统一 LF 换行
├── .gitignore
├── docker-compose.yml
├── pyproject.toml           # 依赖、dev 依赖、pytest 配置
├── uv.lock                  # 依赖锁文件
├── README.md
└── LICENSE
```

### 1.2 每个文件的职责

| 文件 | 作用 | 关键点 |
|---|---|---|
| `docker-compose.yml` | 声明并启动两个依赖服务 | 镜像、环境变量、端口映射、命名卷、healthcheck |
| `.env.example` | 配置模板，提交到仓库 | 只有占位符 `change_me`，说明需要哪些变量 |
| `.env` | 本地真实配置 | 被 `.gitignore` 忽略；密码只放在这里 |
| `app/core/config.py` | 把配置变成类型安全的 Python 对象 | pydantic-settings 自动映射环境变量；`lru_cache` 单例 |
| `app/api/health.py` | 健康检查接口 | 两个探测各自 try/except；2 秒超时；全通 200，否则 503 |
| `app/main.py` | 创建 FastAPI 实例并注册路由 | 后续所有模块都从这里挂载 |
| `tests/test_health.py` | 回归测试 | 正常路径用真实依赖；故障路径用 monkeypatch 模拟 |
| `tests/conftest.py` | pytest 全局初始化 | Windows 下切到 SelectorEventLoop，兼容 psycopg 异步 |
| `.github/workflows/ci.yml` | CI 流水线 | `services` 起临时 Postgres/Redis；ruff + pytest |
| `pyproject.toml` | 项目元数据与工具配置 | 依赖版本范围、`[tool.pytest.ini_options]` |
| `uv.lock` | 依赖精确锁定 | 保证本机与 CI 装到完全相同的版本 |

### 1.3 一次 `/health` 请求的完整链路

```mermaid
flowchart LR
    A[浏览器 / 监控] -->|GET /health| B[uvicorn ASGI 服务器]
    B --> C[FastAPI 路由 health]
    C --> D[check_postgres]
    C --> E[check_redis]
    D -->|SELECT 1，2s 超时| F[(PostgreSQL 5432)]
    E -->|PING，2s 超时| G[(Redis 6379)]
    C --> H{两项都 ok?}
    H -->|是| I[200 status=ok]
    H -->|否| J[503 status=error]
```

1. 浏览器向 `127.0.0.1:8000/health` 发起 GET 请求。
2. `uvicorn` 作为 ASGI 服务器接收 HTTP 请求，交给 FastAPI。
3. FastAPI 按路由找到 `health()` 函数并执行。
4. `health()` 依次调用 `check_postgres()` 和 `check_redis()`：
   - Postgres：建立异步连接（2 秒超时）→ 执行 `SELECT 1` → 关闭连接；
   - Redis：建立客户端（连接/读写超时各 2 秒）→ `PING` → 关闭连接。
5. 两项都返回 `"ok"` 时返回 HTTP 200；任一项失败返回 HTTP 503，并在 `checks` 中给出失败原因。

## 2. 为什么这么做（设计决策）

### 2.1 为什么先搭地基，而不是直接写 RAG 功能

没有基线时，任何新功能都会同时引入“业务 bug”和“环境 bug”，排查成本翻倍。M0 先固定三件事：**依赖怎么起、配置从哪来、怎么证明它活着**。后面 M1 写文档管道、M2 写检索时，只需要关注业务逻辑本身；出问题时也能快速区分是代码问题还是环境问题。

### 2.2 为什么用 Docker Compose 管理 Postgres 和 Redis

- **环境一致**：数据库版本、扩展（pgvector）、配置都在文件里，换电脑或上 CI 一条命令复现，不会出现“我机器上能跑”。
- **隔离干净**：不污染本机，删掉容器即清理；端口、数据卷、网络都由 Compose 管理。
- **可测试**：CI 里用同样的镜像起 `services`，本地和 CI 行为一致。
- **代价**：需要装 Docker Desktop、占一些内存；镜像拉取受网络影响（国内可能需要镜像加速）。单机开发完全够用，将来上生产再换成云数据库或 Kubernetes。

### 2.3 为什么选 PostgreSQL + pgvector，而不是独立向量库

- **一套库解决三类数据**：业务表（文档、任务、工单）、元数据、向量都在 PostgreSQL 里，**事务一致**——文档入库和向量写入可以放在同一个事务里，不会出现“元数据写成功、向量写失败”的不一致。
- **运维简单**：本地只起一个数据库容器；备份、权限、迁移（Alembic）都只有一套。
- **够用**：几十篇文档、几千到几万 chunk，pgvector 的 HNSW 索引完全够。
- **劣势**：超大规模（千万级以上向量）或高并发向量检索时，专用向量库（Milvus、Qdrant）在性能、分布式、过滤能力上更强。我们的取舍是：**先正确、再优化**，并把检索封装在服务层，未来替换成本可控。

### 2.4 为什么选 Redis + arq（而不是 Celery）

M1 的文档解析、切分、向量化是典型耗时任务，需要异步队列。选 arq 的原因：

- 原生 `async`，与 FastAPI、psycopg 异步生态一致；
- 在 Windows 上可直接运行（Celery 在 Windows 上支持不佳，需要额外折腾）；
- 代码简单，适合学习队列原理。

代价是生态和成熟度不如 Celery；若将来需要复杂工作流（链式任务、定时调度、多队列优先级），可以迁移到 Celery 或引入专门的工作流引擎。

### 2.5 为什么用 uv

- 用 Rust 写的 Python 包管理器，依赖解析和安装比 pip 快一个数量级；
- `uv.lock` 锁定精确版本，本地和 CI 一致；
- 一个工具同时管理虚拟环境、依赖、Python 版本和脚本运行（`uv run`），比 pip + venv + requirements.txt 少很多手工步骤。
- 劣势：相对年轻，团队里如果都用 Poetry/conda，需要统一约定。对我们这个单人项目，收益远大于成本。

### 2.6 为什么配置与代码分离

数据库密码、端口、环境这些“部署时才确定”的东西，不应该写死在代码里：

- 代码可以开源/分享，密钥不会跟着泄漏；
- 本地、测试、生产用同一份代码，只换 `.env`；
- `pydantic-settings` 会在启动时做类型校验，`.env` 缺字段或端口不是数字会立刻报错（快速失败），而不是运行到一半才炸。

### 2.7 为什么 `/health` 要真实探测、加超时、失败返回 503

- **真实探测**：假健康检查（永远返回 ok）会骗过 Docker、负载均衡和监控，数据库挂了流量还在打进来。
- **超时（2 秒）**：如果依赖卡死，健康检查不能跟着无限等待，否则探测线程、网关连接都会被拖死。2 秒是“正常本地连接毫秒级完成”和“故障时快速失败”之间的折中，后续可根据 P95 延迟调整。
- **503 状态码**：监控系统、负载均衡、Kubernetes 探针都按 HTTP 状态码判断，200 表示健康、503 表示不可用，比在 200 响应体里写 `healthy: false` 更符合标准。
- **两项独立 try/except**：Postgres 挂了仍能看到 Redis 的状态，方便定位问题；同时避免未捕获异常变成 500 掩盖真实原因。

### 2.8 为什么选 FastAPI + async

- 原生异步，适合“等数据库、等大模型、等 Redis”这类 IO 密集型场景；
- 基于 Pydantic 做请求/响应校验，类型清晰；
- 自动生成 OpenAPI 文档（`/docs`），调试和交付方便；
- 生态与 AI 库衔接好。
- 对比：Flask 偏同步、Django 重且全家桶，对纯 API 服务来说 FastAPI 更轻更合适。

### 2.9 为什么 CI 里用真实 Postgres/Redis，而不是 mock

- `/health` 的价值就在于“真的能连上”，用 mock 测等于只测了代码分支，没测连接、驱动、配置是否真的对；
- GitHub Actions 的 `services` 可以声明式起容器，成本很低；
- 做法：CI 注入与本地相同的环境变量（`POSTGRES_USER` 等），测试代码一行不改就能在 CI 跑通。
- 故障路径则用 `monkeypatch` 替换探测函数，避免测试依赖“手动停服务”。

### 2.10 为什么测试里要处理 Windows 事件循环

Windows 默认事件循环是 `ProactorEventLoop`，psycopg 的异步连接不支持它，会抛 `InterfaceError`。`uvicorn` 在 Windows 下会自动切到 `SelectorEventLoop`，所以浏览器访问正常；而 pytest 的 `TestClient` 使用默认事件循环，于是测试失败。在 `tests/conftest.py` 里统一切换策略即可，生产代码不用改。

## 3. 技术栈工作原理

### 3.1 Docker：镜像、容器、卷、网络

- **镜像（Image）**：只读模板，包含操作系统层、运行时、依赖和启动命令。`pgvector/pgvector:pg16` 就是“PostgreSQL 16 + 预装 pgvector 扩展”的镜像。
- **容器（Container）**：镜像的运行实例，在镜像之上加一层可写层。容器删了，可写层里的数据就没了。
- **卷（Volume）**：由 Docker 管理的持久化存储，挂载进容器。`pgdata:/var/lib/postgresql/data` 让数据库文件落在卷里，容器重建数据仍在。
- **网络（Network）**：Compose 自动创建一个桥接网络，服务之间可用服务名互相访问（容器内连数据库用 `db:5432`，宿主机上的应用用 `localhost:5432`）。
- **端口映射**：`"5432:5432"` 把宿主机端口转发到容器端口，外部才能访问。
- **healthcheck**：Docker 定期在容器内执行检查命令，记录 `healthy` / `unhealthy` 状态。后续应用容器可以用 `depends_on: condition: service_healthy` 等数据库就绪后再启动。
- `docker compose up -d` 做的事情：读取 YAML → 从 `.env` 做变量替换 → 缺镜像则拉取 → 创建网络和卷 → 创建并启动容器 → 持续执行 healthcheck。

### 3.2 PostgreSQL 与 pgvector

- PostgreSQL 是关系型数据库，通过**扩展（Extension）**机制增加能力。`pgvector` 提供 `vector(n)` 数据类型、距离运算符（`<->` L2、`<=>` 余弦、`<#>` 内积）和向量索引（HNSW、IVFFlat）。
- M0 只验证了扩展“可用”（`pg_available_extensions` 里有 `vector 1.0.0`），真正启用要在 M1 的迁移里执行 `CREATE EXTENSION IF NOT EXISTS vector;`，然后建 `vector(1024)` 列和索引。
- 向量检索原理：把文本通过 embedding 模型映射成高维向量，语义相近的文本在空间中距离更近；查询时把问题也向量化，找距离最近的 chunk。HNSW 是近似最近邻索引，用少量精度换大幅速度提升。

### 3.3 Redis

- 内存键值数据库，读写微秒级；单线程事件循环处理命令，天然避免并发竞争。
- `PING` 返回 `PONG` 是最轻量的存活检测。
- `--appendonly yes` 开启 AOF 持久化：每个写命令追加到文件，重启后可恢复。
- 在本项目中的角色：M1 起承担 arq 任务队列，后续做缓存、限流。

### 3.4 FastAPI、ASGI 与 uvicorn

- **ASGI** 是 Python 异步 Web 服务器与应用的接口规范；`uvicorn` 是实现 ASGI 的服务器，负责监听端口、解析 HTTP、调用应用。
- **FastAPI** 基于 Starlette（Web 路由）和 Pydantic（数据校验）。`@router.get("/health")` 把函数注册到路由表；请求进来时匹配路径和方法，执行 async 函数，返回值自动序列化为 JSON。
- `app.include_router(...)` 把子路由挂到主应用，便于按模块拆分（M1 会新增 documents、chat 等路由）。
- `/docs` 是 FastAPI 根据路由与类型注解自动生成的 OpenAPI 文档页。

### 3.5 事件循环与 async/await

- 事件循环是一个调度器：遇到 `await`（等待网络 IO）时，把当前协程挂起，去执行其他就绪任务，IO 完成后恢复。
- 对“等数据库、等模型接口”这种 IO 密集型服务，异步能在单进程内同时服务大量请求；CPU 密集型任务（如本地重排模型推理）则要放到线程池或独立进程。
- Windows 有两种事件循环：`ProactorEventLoop`（默认，基于 IOCP）和 `SelectorEventLoop`（基于 select）。psycopg 异步依赖 `add_reader` 这类能力，只能跑在 Selector 上。

### 3.6 pydantic-settings

- `BaseSettings` 子类的字段会自动从**环境变量**和 `.env` 文件读取，变量名大小写不敏感（`postgres_user` ↔ `POSTGRES_USER`）。
- 读取优先级：环境变量 > `.env` 文件 > 字段默认值。CI 里没有 `.env`，直接靠 job 的 `env` 注入。
- 实例化时做类型转换和校验（`postgres_port: int` 会把字符串 `"5432"` 转成整数），缺失必填字段直接抛错。
- `extra="ignore"` 忽略 `.env` 中未声明的变量；`@lru_cache` 保证配置只解析一次。

### 3.7 uv

- `uv init` 生成 `pyproject.toml`；`uv add` 解析依赖、写入 `pyproject.toml` 与 `uv.lock`、安装到 `.venv`；
- `uv sync --dev` 按锁文件精确还原环境（含 dev 依赖组）；
- `uv run <cmd>` 在项目虚拟环境中执行命令，不用手动 activate。

### 3.8 psycopg3 async 与 redis-py asyncio

- `await psycopg.AsyncConnection.connect(dsn, connect_timeout=2)`：建立异步连接；`connect_timeout` 是 libpq 参数，单位秒。`await conn.execute("SELECT 1")` 验证连接可用；`await conn.close()` 释放。
- `Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2)`：连接超时和读写超时都为 2 秒；`await client.ping()`；`await client.aclose()` 关闭连接池。
- 每次请求新建连接适合 M0 的健康检查；M1 起业务查询会用连接池（SQLAlchemy async engine / psycopg pool）复用连接。

### 3.9 pytest、TestClient、monkeypatch、conftest

- `TestClient(app)` 在进程内模拟 HTTP 请求，不需要真的起 uvicorn 端口；
- `monkeypatch.setattr(module, "name", fake)` 在测试期间替换函数，用来模拟 Redis 故障；
- `tests/conftest.py` 会被 pytest 自动加载，适合放全局 fixture 和环境初始化（本项目的 Windows 事件循环策略）。

### 3.10 ruff

- 用 Rust 实现的 linter + formatter，速度极快；规则用字母数字编号（如 `I001` import 排序、`BLE001` 盲抓异常）。
- `# noqa: BLE001 - 原因` 可以就地豁免某一行的规则，**只对所在行生效**；豁免时必须写原因，否则就是技术债。
- `ruff check . --fix` 自动修复可修的项；`ruff format .` 统一代码格式。

### 3.11 GitHub Actions

- workflow 文件必须放在仓库根目录的 `.github/workflows/` 下，YAML 描述“何时触发（on）、在什么机器跑（runs-on）、分哪些 job、每个 job 有哪些步骤（steps）”。
- `services` 为 job 启动附属容器（Postgres、Redis），并映射端口到 runner 的 localhost；
- `actions/checkout` 拉代码，`astral-sh/setup-uv` 安装 uv，然后 `uv sync --dev`、`uv run ruff check .`、`uv run pytest -q`。

## 4. 优劣势对比

| 决策点 | 我们的选择 | 优势 | 劣势 / 风险 | 何时考虑换 |
|---|---|---|---|---|
| 依赖环境 | Docker Compose | 一致、隔离、可复现、CI 同款 | 占资源、拉镜像受网络影响 | 生产环境换托管数据库 / K8s |
| 向量存储 | PostgreSQL + pgvector | 一套库、事务一致、运维简单 | 超大规模性能不如专用向量库 | 千万级向量或高并发检索时评估 Qdrant / Milvus |
| 异步队列 | Redis + arq | 原生 async、Windows 可用、简单 | 生态小、复杂工作流支持弱 | 需要链式任务 / 调度 / 多队列时评估 Celery |
| 包管理 | uv | 快、锁版本、一体化 | 相对年轻、团队普及度一般 | 团队统一要求 Poetry / conda 时 |
| Web 框架 | FastAPI | 异步、类型校验、自动文档 | 生态不如 Django 全，复杂后台需自己拼 | 需要完整后台管理时可加插件或换框架 |
| 配置管理 | pydantic-settings | 类型安全、启动即校验、易测试 | 需要理解字段映射规则 | 配置极复杂时引入配置中心 |
| 健康检查 | 真连 + 超时 + 503 | 真实反映依赖状态、防拖死 | 每次探测有一次连接开销 | 高频探测时加缓存或拆 liveness / readiness |
| 测试策略 | 真实依赖集成 + 局部 monkeypatch | 覆盖真实连接与故障分支 | CI 需起服务容器、稍慢 | 单元测试增多后分层组织 |
| Lint/Format | ruff | 快、规则全、一个工具搞定 | 部分规则较严格需显式豁免 | 团队已有 flake8/black 体系时 |
| 健康检查失败粒度 | 每项独立 try/except | 能同时看到各依赖状态 | 代码略多 | 依赖很多时可抽成通用探测框架 |

## 5. 关键代码逐段讲解

### 5.1 `docker-compose.yml`

- `image: pgvector/pgvector:pg16`：直接选带 pgvector 的官方兼容镜像，省去自己编译扩展；
- `environment`：把 `.env` 的变量显式注入容器（Compose 的 `${VAR}` 替换只发生在宿主机侧，不会自动进容器）；
- `volumes: pgdata:/var/lib/postgresql/data`：命名卷持久化数据；
- `healthcheck`：`pg_isready` / `redis-cli ping` 作为就绪判据；
- `restart: unless-stopped`：异常退出自动重启；
- 末尾 `volumes:` 声明命名卷，供上面引用。

### 5.2 `app/core/config.py`

- `Settings(BaseSettings)` 声明配置字段，必填项没有默认值（`postgres_user` 等），缺失即启动失败；
- `model_config` 指定 `.env` 路径、编码、忽略多余变量；
- `postgres_dsn` / `redis_url` 用 `@property` 拼装，调用方不用关心连接串格式；
- `get_settings()` 用 `@lru_cache` 做成单例，避免每次请求重复读文件。

### 5.3 `app/api/health.py`

- 探测逻辑拆成两个独立 async 函数，便于测试时单独替换；
- 每个探测内部 `try / except Exception`，把异常类型名作为错误信息返回，不让单个依赖异常变成 500；
- 连接放在 `try/finally` 中关闭，避免连接泄漏；
- `all(value == "ok" ...)` 统一判定，200 / 503 由 `JSONResponse` 控制；
- 两处 `except Exception` 是有意的宽捕获（健康检查边界），用 `# noqa: BLE001` 注明原因。

### 5.4 `app/main.py`

- 只做应用组装：创建 `FastAPI` 实例、挂载路由。后续每个模块的路由都从这里注册，保持入口干净。

### 5.5 `tests/test_health.py` 与 `conftest.py`

- `test_health_ok` 走真实依赖，验证连接串、驱动、配置整条链路；
- `test_health_degraded_when_redis_down` 用 `monkeypatch` 替换 `check_redis`，验证 503 分支与错误信息；
- `conftest.py` 在 Windows 下切换事件循环策略，解决 psycopg 异步与 TestClient 的兼容问题。

### 5.6 `.github/workflows/ci.yml`

- `on: push / pull_request`：推送到 main 或提 PR 时触发；
- `services` 起 Postgres（带 pgvector）与 Redis，并配 healthcheck 选项；
- `env` 注入与本地一致的变量，让 `Settings` 无需 `.env` 也能工作；
- 步骤依次是：拉代码 → 装 uv → 同步依赖 → lint → 测试。

## 6. 踩坑实录

| 现象 | 根因 | 解决 | 教训 |
|---|---|---|---|
| 把 YAML 粘进 cmd，报“不是内部或外部命令” | 混淆了“文件内容”和“终端命令”；且 cmd 不认 PowerShell 语法 | 用编辑器或正确的 shell 命令写入文件 | 看代码块语言标记；先确认提示符是 `PS` 还是 cmd |
| `.env` 不存在 | `.env` 被 `.gitignore` 忽略，需要本地创建 | 复制 `.env.example` 为 `.env`，用 ASCII 编码写入避免 BOM | 配置模板入库、真实配置本地生成 |
| pytest 中 `/health` 返回 `error: InterfaceError` | Windows 默认 ProactorEventLoop 不支持 psycopg 异步 | `tests/conftest.py` 切到 `WindowsSelectorEventLoopPolicy` | 环境差异要在测试层显式处理 |
| ruff 报 `BLE001`，改了一处仍报 | `noqa` 只对所在行生效，两处 `except Exception` 都要标注 | 两处都加 `# noqa: BLE001 - 原因` | 豁免要带原因，且逐处检查 |
| CI 完全没有运行记录 | workflow 被建在 `新建文件夹/workflows/ci.yml` | 移到 `.github/workflows/ci.yml` 并推送 | GitHub 约定路径必须精确；`.github` 用命令行创建 |
| `git push` 报 `Connection was reset` | 直连 github.com 被重置，本机代理未开 | 启动代理（127.0.0.1:7892），配置 `http.proxy` / `https.proxy` | 区分“代码问题”和“网络问题”，先看错误类型 |
| `LF will be replaced by CRLF` 警告 | Windows `core.autocrlf=true` | 加 `.gitattributes`：`* text=auto eol=lf` | warning 不等于失败，但要理解换行规则 |
| 本地提交成功但 GitHub 没变化 | 只 commit 没 push（`origin/main` 落后） | `git push` 后核对 `origin/main` | 用 `git status` / `git log origin/main` 验证远程状态 |

## 7. 验收记录

| 验收项 | 命令 / 方式 | 结果 |
|---|---|---|
| 容器健康 | `docker compose ps` | `knowpilot-db`、`knowpilot-redis` 均 `Up (healthy)` |
| pgvector 可用 | `docker exec knowpilot-db psql ... pg_available_extensions` | `vector 1.0.0` |
| Redis 可用 | `docker exec knowpilot-redis redis-cli ping` | `PONG` |
| 正常路径 | 浏览器访问 `/health` | 200，`{"status":"ok","checks":{"postgres":"ok","redis":"ok"}}` |
| 故障路径 | 停掉 Redis 后访问 `/health` | 503，`{"status":"error","checks":{"postgres":"ok","redis":"error: TimeoutError"}}` |
| 单元测试 | `uv run pytest -q` | `2 passed` |
| 静态检查 | `uv run ruff check .` | `All checks passed!` |
| CI | GitHub Actions | `CI` workflow `completed / success` |
| 密钥安全 | `git check-ignore .env` | 输出 `.env`，未被提交 |

提交记录：`c6cdcb3`（立项）→ `0b1e00b`（Compose 编排）→ `9414c75`（应用骨架与测试）→ `72b4ad5`（CI 路径修正）。

## 8. 面试怎么讲

**Q1：为什么健康检查要真实连依赖？超时怎么定？**
> 假健康检查会骗过编排系统和监控，依赖挂了还报正常。我们真实执行 `SELECT 1` 和 `PING`，超时设 2 秒：本地正常是毫秒级，2 秒足够宽松；故障时能快速失败，不会拖死探测。任一项失败返回 503，并用 `checks` 字段标明是谁挂了。

**Q2：为什么用 pgvector，不用 Milvus / Qdrant？**
> 现阶段数据量在万级 chunk，pgvector 完全够用，而且业务表、元数据、向量同库同事务，运维和一致性成本最低。向量检索封装在服务层，真到千万级或高并发再换专用向量库，迁移面可控。

**Q3：配置和密钥怎么管理？**
> 用 pydantic-settings 从 `.env` 和环境变量读取，代码里没有密码；`.env` 被 gitignore，仓库只提交 `.env.example` 模板。配置有类型校验，缺失或格式错会在启动时直接失败，CI 里通过 job env 注入。

**Q4：CI 里怎么测依赖数据库的代码？**
> GitHub Actions 的 `services` 起 pgvector 和 Redis 容器，注入与本地一致的环境变量，跑同一套 pytest。正常路径真实连接，故障路径用 monkeypatch 替换探测函数，保证测试稳定不依赖手动停服务。

**Q5：这个阶段踩过什么坑？**
> 典型的是 Windows 下 psycopg 异步在 TestClient 里报 `InterfaceError`，根因是默认的 ProactorEventLoop 不支持它；uvicorn 会自动切 Selector，所以浏览器访问正常。我们在 `conftest.py` 统一切换事件循环策略解决，并理解了问题出在运行环境而不是业务代码。

## 9. 下一步：M1 文档接入管道

M0 留下的东西会被直接复用：`Settings` 扩展 embedding/LLM 配置；`docker-compose.yml` 的 Postgres（pgvector）与 Redis 分别承担向量存储和任务队列；CI 的 services 继续用于集成测试。

M1 要做的事：

1. 建模拟企业语料包（HR / 产品 / 客服 + 公开文档补充）；
2. 统一文档模型（Block：类型、文本、页码、标题路径、字符偏移）与 PDF / DOCX / MD / HTML 适配器；
3. 结构感知切分 + small-to-big 父子块；
4. embedding 批量向量化 + pgvector + jieba/tsvector 全文索引；
5. arq 异步任务 + 状态机 + sha256 幂等 + 重试；
6. 上传、状态查询与 chunk 查询 API。

完成后同样会输出 `docs/milestones/M1-ingestion.md`。
