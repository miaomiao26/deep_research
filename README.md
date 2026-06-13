# DeepResearch Multi-Agent Assistant

一个面向调研报告生成的多 Agent 应用。系统会根据用户问题自动选择快速回答或深度调研链路；深度链路包含任务规划、Web Search、本地 RAG、证据评估、结论分析、反思补搜和 Markdown 报告生成。

这个项目的定位不是简单的 ChatBot，而是一个可演示、可扩展、可排障的 Agent 工程样例，适合作为 Agent 开发、RAG 应用开发、AI 应用工程实习作品集项目。

## 项目亮点

- 多 Agent 编排：基于 LangGraph 将意图识别、规划、检索、证据评估、分析和写作拆成独立节点。
- 双源证据检索：同时支持 Web Search 和本地知识库 RAG，并在报告中保留来源 ID，方便追踪结论依据。
- 本地知识库：支持 Markdown/TXT 上传、文本切块、向量化入库、Milvus 相似度检索和租户/用户过滤。
- 记忆增强：支持按 tenant、user、thread 注入历史上下文，适合连续调研场景。
- 流式过程展示：后端通过 Server-Sent Events 返回每个 Agent 的执行状态，前端实时展示调研进度。
- 工程化排障：提供健康检查、知识库状态接口、重复文件预检，并沉淀了 Milvus collection load 异常排查经验。

## 技术栈

- 后端：Python、FastAPI、LangGraph、LangChain、Pydantic、Uvicorn
- 前端：Vue 3、TypeScript、Vite
- RAG 与存储：Milvus、PostgreSQL、Redis、DashScope Embeddings
- 模型：默认使用 DashScope Qwen，可通过配置切换
- 通信：REST API、Server-Sent Events

## 系统架构

```mermaid
flowchart LR
  User["用户问题"] --> Frontend["Vue 工作台"]
  Frontend --> API["FastAPI / SSE"]
  API --> Intent["Intent Router"]
  Intent -->|简单问题| Direct["Direct Answer"]
  Intent -->|复杂调研| Plan["Planner"]
  Plan --> Web["Web Search"]
  Plan --> Local["Local RAG"]
  Web --> Judge["Evidence Judge"]
  Local --> Judge
  Judge --> Analyst["Analyst"]
  Analyst -->|证据不足| Reflect["Reflect / 补搜"]
  Reflect --> Web
  Reflect --> Local
  Analyst --> Writer["Report Writer"]
  Direct --> Result["最终回答"]
  Writer --> Result
```

## 核心流程

1. 用户在前端输入调研问题。
2. 后端判断问题复杂度，简单问题走 direct answer，复杂问题进入多 Agent 调研链路。
3. Planner 拆解调研任务，决定是否需要 Web Search、本地 RAG 或两者结合。
4. Web Search 和 Local RAG 返回候选证据。
5. Evidence Judge 对证据做去重、过滤和可信度评估。
6. Analyst 生成阶段性结论；如果证据不足，Reflect 触发补搜。
7. Writer 输出结构化 Markdown 报告，并保留来源引用。

## 本地启动

### 1. 准备环境

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

编辑 `.env`，至少填写：

```env
DASHSCOPE_API_KEY=your_dashscope_api_key
MODEL=qwen-plus
```

如需启用本地知识库，请确保 Milvus 已启动并暴露 `19530` 端口。

### 2. 启动后端

```powershell
python -m uvicorn app.app_main:app --reload --host 0.0.0.0 --port 8000
```

健康检查：

```powershell
curl http://127.0.0.1:8000/health
```

### 3. 启动前端

```powershell
cd front\agent_front
npm install
npm run dev
```

访问：

```text
http://127.0.0.1:5173
```

## 配置说明

主要配置位于 `.env` 和 `config.json`。

| 配置项 | 说明 |
| --- | --- |
| `DASHSCOPE_API_KEY` | DashScope 模型和 embedding 调用密钥 |
| `MODEL` | 对话模型名称 |
| `enable_memory` | 是否启用记忆增强 |
| `enable_milvus` | 是否启用 Milvus 向量检索 |
| `milvus_host` / `milvus_port` | Milvus 服务地址 |
| `milvus_collection` | 本地知识库 collection 名称 |
| `postgres_dsn` | PostgreSQL 连接地址 |
| `redis_url` | Redis 连接地址 |

## API 示例

普通阻塞调用：

```powershell
curl -X POST http://127.0.0.1:8000/api/v1/research/run `
  -H "Content-Type: application/json" `
  -d "{\"query\":\"调研企业知识库 Agent 平台市场\",\"user_id\":\"demo\",\"thread_id\":\"demo-thread\",\"tenant_id\":\"demo\",\"max_iterations\":2,\"enable_memory\":false}"
```

流式调用：

```text
POST /api/v1/research/stream
Content-Type: application/json
```

```json
{
  "query": "对比 RAG 与多 Agent 调研助手的优缺点",
  "user_id": "demo",
  "thread_id": "demo-thread",
  "tenant_id": "demo",
  "max_iterations": 2,
  "enable_memory": false
}
```

## 本地知识库

当前支持上传：

- `.md`
- `.markdown`
- `.txt`

状态接口：

```powershell
curl http://127.0.0.1:8000/api/v1/knowledge/status
```

预检接口：

```powershell
curl -X POST http://127.0.0.1:8000/api/v1/knowledge/preflight `
  -F "files=@test_docs/milvus_rag_test.md" `
  -F "tenant_id=demo_tenant" `
  -F "user_id=demo_user"
```

上传接口：

```powershell
curl -X POST http://127.0.0.1:8000/api/v1/knowledge/upload `
  -F "files=@test_docs/milvus_rag_test.md" `
  -F "tenant_id=demo_tenant" `
  -F "user_id=demo_user"
```

上传成功后，后续调研会自动通过 `local_rag` 节点检索这些资料。

## 推荐演示场景

1. 在前端上传 `test_docs/milvus_rag_test.md`。
2. 提问：`Milvus 在 RAG 系统中主要承担什么角色？`
3. 观察系统从本地知识库召回相关片段。
4. 再提问：`调研企业知识库 Agent 平台市场，按市场规模、主要竞品、收费模式输出。`
5. 观察多 Agent 链路中的规划、搜索、证据评估、分析和报告生成过程。

## 排障记录：Milvus Loading 0%

项目开发过程中遇到过 Milvus collection 在 Attu 中一直显示 `Loading` 的问题。排查结果如下：

```text
num_entities = 6
load_state = Loading
loading_progress = 0%
query_segment_info = []
```

Milvus 容器日志中的关键错误：

```text
failed to read .../_stats/bloom_filter.101/...: key not found
failed to load growing segment
failed to subscribe channel
```

结论：旧 collection 的 segment 持久化文件或 stats 元数据不完整，QueryNode 无法加载该 segment。该问题发生在 Milvus 容器及其存储状态中，不是前端路由、FastAPI 接口或 embedding 维度错误。

处理方式：

- 停止继续向异常 collection 上传文件。
- 删除或更换 collection 后重新入库。
- 避免在入库、flush、index、load 阶段重启 Milvus/Docker。
- 不建议使用 `milvusdb/milvus:v3.0-beta` 作为长期开发镜像，推荐切换稳定版本。

## 测试

运行后端测试：

```powershell
.\venv\Scripts\python.exe -m pytest app/test
```

运行前端构建检查：

```powershell
cd front\agent_front
npm run build
```

## 简历描述

可以这样概括：

> 基于 FastAPI、LangGraph、LangChain、Vue 和 Milvus 实现 DeepResearch 多 Agent 调研系统，支持意图识别、任务规划、联网搜索、本地 RAG 检索、证据评估、反思补搜、记忆增强和 Markdown 报告生成；通过 SSE 实现调研过程流式返回，并设计本地知识库预检、重复文件检测和 Milvus 状态排障流程。

面试可以重点讲：

- 为什么将调研流程拆成多个 Agent 节点，而不是一次性调用大模型。
- LangGraph 中状态如何在 planner、search、judge、analyst、writer 之间流转。
- Web Search 和本地 RAG 的结果如何合并、过滤和引用。
- 如何通过来源 ID 降低报告编造引用的风险。
- 如何定位 Milvus collection `Loading 0%`，以及为什么重建 collection 是更合理的处理方式。
- 前端如何通过 SSE 展示 Agent 执行过程，降低长任务等待的不确定性。

## 后续改进

- 增强知识库状态接口，返回 collection 是否存在、实体数、load state、loading progress、索引状态和最近错误。
- 支持 PDF、Word、网页 URL 入库。
- 增加报告导出为 PDF/Word 的能力。
- 增加 RAG 评测面板，展示 raw、kept、dropped 的来源统计。
- 增加端到端测试，覆盖上传、预检、检索、流式报告生成和错误提示。
