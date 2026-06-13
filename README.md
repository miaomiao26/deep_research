# DeepResearch Multi-Agent Assistant

一个面向调研报告生成的多 Agent 应用。系统会根据用户问题自动选择快速回答或深度调研链路；深度链路包含任务规划、Web 检索、本地知识库检索、证据评估、结论分析、反思补搜和 Markdown 报告生成。

## 项目亮点

- **多 Agent 编排**：基于 LangGraph 将意图识别、规划、检索、证据裁判、分析和写作拆成独立节点。
- **双源证据检索**：同时支持 Web Search 和本地 RAG，输出时保留来源 ID，便于追踪结论依据。
- **证据治理**：对来源做去重、相关性过滤、可信度提示和非法引用清理，降低报告幻觉风险。
- **流式过程展示**：后端通过 Server-Sent Events 返回每个 Agent 的执行状态，前端实时展示调研进度。
- **记忆增强**：支持按 user、thread、tenant 维度注入历史上下文，适合连续调研场景。

## 技术栈

- 后端：Python、FastAPI、LangGraph、LangChain、Pydantic、Uvicorn
- 前端：Vue 3、TypeScript、Vite
- 检索与记忆：Web Search、本地 RAG、Redis/PostgreSQL/Milvus 可选
- 模型：默认使用 DashScope Qwen，可在配置中替换

## 架构

```mermaid
flowchart LR
  User["用户问题"] --> API["FastAPI / SSE"]
  API --> Intent["Intent Router"]
  Intent -->|简单问题| Direct["Direct Responder"]
  Intent -->|复杂调研| Plan["Planner"]
  Plan --> Web["Web Scout"]
  Plan --> Local["Local RAG Scout"]
  Web --> Judge["Evidence Judge"]
  Local --> Judge
  Judge --> Analyst["Analyst"]
  Analyst -->|证据不足| Reflect["Reflect / 补搜"]
  Reflect --> Web
  Reflect --> Local
  Analyst --> Writer["Writer"]
  Direct --> Result["最终回答"]
  Writer --> Result
```

## 快速启动

### 1. 后端

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

编辑 `.env`，至少填写：

```env
DASHSCOPE_API_KEY=你的 DashScope API Key
MODEL=qwen-plus
```

启动服务：

```powershell
python -m uvicorn app.app_main:app --reload --host 0.0.0.0 --port 8000
```

健康检查：

```powershell
curl http://127.0.0.1:8000/health
```

### 2. 前端

```powershell
cd front\agent_front
npm install
npm run dev
```

访问：

```text
http://127.0.0.1:5173
```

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

## 推荐演示问题

- 调研“企业知识库 Agent 平台”市场，按市场规模、主要竞品、收费模式输出，并附来源。
- 对比“纯大模型直答”“RAG + Agent”“多 Agent 协作”三种方案，给出适用场景和推荐结论。
- 把“上线一个可用的 DeepResearch MVP”拆成两周计划，按每天任务、验收标准和风险点输出。

## 求职讲法

简历描述可以写：

> 基于 FastAPI、LangGraph、LangChain 和 Vue 实现多 Agent 深度调研系统，支持意图识别、任务规划、联网搜索、本地 RAG 检索、证据评估、反思补搜和 Markdown 报告生成；通过 SSE 实现调研过程流式返回，并设计引用 ID 校验机制，降低报告幻觉引用风险。

面试时重点讲：

- 为什么将调研流程拆成多个 Agent，而不是一次性调用大模型。
- LangGraph 中状态如何在 planner、search、judge、analyst、writer 之间流转。
- Web Search 和本地 RAG 的结果如何合并、去重和过滤。
- 为什么需要引用 ID 校验，以及它如何降低“编造来源”的风险。
- 流式输出如何提升用户体验，以及前后端如何配合。

## 后续改进方向

- 扩展 PDF、Word、网页 URL 入库能力，当前版本已支持 Markdown/TXT 上传。
- 增加报告导出为 PDF/Word 的能力。
- 增加检索质量评估面板，展示 raw、kept、dropped 的来源统计。
- 增加单元测试和端到端测试，覆盖引用校验、检索过滤和 API 请求。

## 本地知识库上传

当前版本已经支持上传 Markdown/TXT 文档写入本地 RAG 知识库。上传成功后，后续调研会自动通过 `local_rag` 节点检索这些资料。

支持格式：

- `.md`
- `.markdown`
- `.txt`

状态接口：

```powershell
curl http://127.0.0.1:8000/api/v1/knowledge/status
```

上传接口：

```powershell
curl -X POST http://127.0.0.1:8000/api/v1/knowledge/upload `
  -F "files=@docs/example.md" `
  -F "tenant_id=demo_tenant" `
  -F "user_id=demo_user"
```

也可以在前端工作台的“本地知识库”区域选择多个 Markdown/TXT 文件上传。
