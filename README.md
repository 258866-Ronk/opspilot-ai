# OpsPilot AI — 企业级智能 IT 运维 Agent 平台

> 基于 FastAPI + LangGraph 思想 + RAG 的智能运维诊断 Agent。支持故障诊断、多工具自主编排、企业知识检索、人工审批与执行轨迹追踪。

## ⭐ 怎么打开（最简单）

在 Windows 文件资源管理器里进入本项目文件夹 `opspilot-ai`：

1. **双击 `一键启动.bat`** → 会自动启动后端服务，并打开浏览器控制台
2. 等几秒，浏览器里出现登录页 → 输入 `operator` / `123456` → 登录即可用
3. 用完想关：双击 `停止服务.bat`，或直接关掉那个黑色的 "OpsPilot AI Backend" 窗口

> 当前服务已经在运行的话，直接双击 `frontend/index.html` 打开控制台即可（登录 operator / 123456）。

---

## 一、项目亮点速览

- **工具规划**：Planner 根据问题类型选择工具（HTTP 500 → 日志+监控+数据库+RAG；Redis 故障 → 监控+日志+RAG），不同问题走不同工具组合。
- **双栈可降级设计**：
  - LLM：配了 DeepSeek 兼容 API 走 Function Calling；**没配则用内置规则引擎，全功能可演示**。
  - 数据库：默认 SQLite 零依赖开箱即跑；改一行配置切 PostgreSQL + pgvector。
  - 向量：默认本地哈希向量；可切换 BGE 中文语义模型。
- **完整企业特性**：JWT + RBAC 三级权限、高风险操作人工审批（含参数签名防篡改）、审计日志、执行轨迹、SSE 实时推送。
- **可评测**：仓库内 32 例历史记录按工具集合回放，召回率 **98.96%**，精确率 **77.60%**，完全匹配 **17/32**。详见下方口径。

## 二、5 分钟快速启动

### 方式 A：零依赖演示（推荐，你现在的环境）

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\python.exe -m pip install -r requirements-core.txt
# 启动
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开：
- API 文档：http://127.0.0.1:8000/docs
- 控制台前端：**直接双击 `frontend/index.html`**（无需 npm）

### 方式 B：接入真实 LLM（可选）

复制 `backend/.env.example` 为 `backend/.env`，填入：
```
LLM_API_KEY=你的key
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
```
重启后自动切换为真实模型驱动的工具选择（根目录 `/` 接口的 `llm_mode` 会变成 `real`）。

### 方式 C：生产基础设施（可选）

```bash
docker compose up -d   # 启动 PostgreSQL(pgvector) + Redis
```
然后 `.env` 里把 `DATABASE_URL` 改成 postgresql+asyncpg 连接串。

## 三、演示账号

| 账号 | 密码 | 角色 | 权限 |
|---|---|---|---|
| operator | 123456 | 运维员 | 发起诊断、看报告 |
| manager | 123456 | 运维负责人 | 审批高风险操作、管工单 |
| admin | 123456 | 管理员 | 管用户、知识库 |

## 四、体验路径

1. 登录控制台 → 运维总览看微服务健康状态。
2. Agent 诊断 → 点快捷问题「订单服务大量 HTTP 500」→ 看右侧**实时执行过程**（节点→工具→证据）。
3. 执行轨迹 → 查看节点耗时、工具参数、完整证据链。
4. 知识库 → 语义检索「数据库连接池耗尽怎么办」。
5. 接真实 LLM 后，可触发 `restart_service` 高风险操作 → 用 manager 登录审批（含参数签名防篡改校验）。

## 五、技术栈

| 层 | 技术 | 说明 |
|---|---|---|
| 前端 | 原生 JS 单页控制台 | 零构建；Vue3 版结构见设计文档 |
| API | FastAPI + Pydantic | 统一响应、参数校验 |
| 鉴权 | JWT + bcrypt + RBAC | 三级角色 |
| Agent | LangGraph 思想自研图引擎 | 状态/节点/条件边/循环；附 LangGraph 迁移路径 |
| LLM | DeepSeek 兼容 API / 规则引擎 | Function Calling，可插拔 |
| RAG | 切片 + 哈希/BGE 向量 + 余弦检索 | 可选 pgvector |
| 存储 | SQLite / PostgreSQL+pgvector | 双栈 |
| 缓存 | Redis（可选） | |
| 部署 | Docker Compose | |

## 六、项目结构

```
opspilot-ai/
├── backend/app/
│   ├── core/        # 配置、安全、日志
│   ├── api/         # 路由与端点
│   ├── agent/       # LLM封装、State、节点、图编排  ← Agent 核心
│   ├── tools/       # 工具实现 + 注册中心 + 风险等级
│   ├── rag/         # 加载/切片/Embedding/检索
│   ├── models/      # 数据库实体
│   ├── schemas/     # 接口 Schema
│   └── services/    # 业务编排
├── frontend/index.html  # 免构建控制台
├── database/init.sql    # PostgreSQL DDL
├── mock-data/           # 模拟运维数据
├── docs/                # PRD / 架构 / 数据库
└── tests/               # 端到端 + 审批 + 评测脚本与报告
```

## 七、测试与评测

在仓库根目录执行。离线回放只需 Python 标准库。

```bash
python -m unittest discover -s tests -p test_evaluation_metrics.py -v
python tests/evaluate.py --replay tests/eval_report.json
```

原始报告 `tests/eval_report.json` 保持不变。回放结果写入 `tests/eval_replay.json`，按案例 ID 与 `test_cases.json` 对齐。历史记录仅含去重后的工具名称和已计算的关键词分数，无法据此判断调用顺序、重复次数、参数正确性或真实模型表现。

| 历史回放指标 | 结果 | 计算方法 |
|---|---:|---|
| 工具召回率 | 98.96% | 命中工具数 / 期望工具数，原报告标为工具选择准确率 |
| 工具精确率 | 77.60% | 命中工具数 / 实际工具数 |
| 工具 F1 | 83.38% | 每例计算精确率与召回率的调和平均，再取均值 |
| 完全匹配率 | 53.13% | 17 例集合一致，另有 14 例多调、1 例漏调 |

每例等权。实际和期望都为空时记满分，只有一方为空时记零。非完成状态、请求异常和缺失结果均保留在分母中，按零分计入，脚本返回非零退出码。耗时只对已完成案例取平均。关键词分数沿用历史记录，不能衡量答案事实正确性。

启动后端并安装其依赖后，可运行以下检查。新评测使用本地接口，输出 `tests/eval_live.json`，如配置了真实模型可能产生费用。评测账户可通过环境变量 `OPSPILOT_USER` 和 `OPSPILOT_PASSWORD` 设置。

```bash
python tests/e2e_test.py
python tests/evaluate.py
cd backend
.venv/Scripts/python.exe ../tests/test_approval.py
```
