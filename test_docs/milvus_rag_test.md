# Milvus RAG 测试文档

来源线索：
- Milvus 官方文档：https://milvus.io/docs/overview.md
- Milvus 架构文档：https://milvus.io/docs/architecture_overview.md
- Milvus 维基百科条目：https://en.wikipedia.org/wiki/Milvus_(vector_database)

说明：本文档是为了测试本项目的本地知识库、Milvus 入库、向量检索和 local_rag 证据注入而整理的中文测试材料。内容为原创整理，不是网页原文复制。

## 1. Milvus 是什么

Milvus 是一个面向向量数据的开源数据库，常用于相似度搜索、语义检索、推荐系统、多模态检索和 RAG 应用。它由 Zilliz 发起，并进入 LF AI & Data Foundation 生态，采用 Apache 2.0 许可证。

在 RAG 场景中，Milvus 通常承担“向量存储与召回”的职责。业务文档会先被切分成片段，再通过 embedding 模型转成向量，随后写入 Milvus collection。用户提出问题时，系统同样将问题转成向量，并在 Milvus 中查找语义相近的文档片段。

这个项目当前的本地知识库流程正是这种模式：上传 Markdown 或 TXT 文件后，后端会把文本切块、生成向量，并写入名为 mult_agent_memory 的 Milvus 集合。调研流程执行时，local_rag 节点会从 Milvus 检索相关证据，再把证据交给后续分析节点使用。

## 2. 为什么 Milvus 适合 RAG

RAG 系统需要解决两个问题：第一，如何把大量非结构化资料变成可检索的数据；第二，如何在用户问题出现时快速找到相关上下文。Milvus 的价值在于，它专门针对高维向量做索引、存储和近似最近邻搜索，可以把“关键词匹配”扩展成“语义相似度匹配”。

例如，文档中写的是“向量数据库支持相似度搜索”，用户问“怎么通过语义找到相近资料”，传统关键词检索可能匹配不稳定，而向量检索可以利用 embedding 表示的语义距离找到相关片段。

Milvus 支持多种索引和搜索能力，包括 HNSW、IVF、DiskANN、FLAT 等。不同索引适合不同规模、延迟和召回率要求。测试本项目时，不需要一开始调优索引，只需要确认文档能成功入库、查询能返回相关片段、local_rag 能把证据注入调研链路。

## 3. 三种部署形态

Milvus 常见部署形态包括 Lite、Standalone 和 Distributed。

Milvus Lite 更适合本地原型验证和轻量场景，可以作为 Python 库嵌入应用。

Milvus Standalone 适合单机 Docker 部署，组件被打包到较简单的运行环境中，便于开发机测试。你当前通过 Docker Desktop 打通的 127.0.0.1:19530 更接近 Standalone 使用方式。

Milvus Distributed 适合 Kubernetes 集群和大规模生产环境，可以让查询、数据写入、索引构建等组件独立扩缩容。

对当前项目而言，Standalone 已经足够。测试重点不是分布式能力，而是确认 FastAPI 后端、DashScope embedding、LangChain Milvus 向量存储和本地调研流程之间能顺利打通。

## 4. Milvus 的架构要点

Milvus 采用云原生和模块化架构，强调存储与计算解耦。它可以通过代理层接收客户端请求，并由查询、数据写入、索引等组件分别处理不同任务。

在较大的系统里，Query Node 负责查询相关工作，Data Node 负责数据写入和数据处理，Index Node 负责索引构建。这样的拆分让系统可以根据读多写少、写多读少或索引压力分别扩容。

从 RAG 应用角度看，这些架构细节最终表现为三个用户可感知能力：写入文档后可以被稳定保存；查询问题时可以较快返回相关文本；资料规模增长后仍有继续扩展的空间。

## 5. 本项目中的测试方法

可以把本文档上传到本项目知识库，然后提出以下测试问题：

1. Milvus 在 RAG 系统中主要承担什么角色？
2. 为什么向量检索比单纯关键词检索更适合语义问题？
3. Milvus Lite、Standalone、Distributed 分别适合什么场景？
4. 当前项目为什么用 Standalone 就够测试？
5. Query Node、Data Node、Index Node 大致负责什么？

如果系统正常，local_rag 应该能返回与这些问题相关的片段，并在最终调研报告中提到“向量存储与召回”“embedding”“mult_agent_memory”“Standalone”“Query Node”等关键词。

## 6. 预期验证结果

上传成功时，接口应该返回 ok=true，并显示 chunks 数量大于 0。

检索成功时，Milvus 集合 mult_agent_memory 中应该能找到本文档的若干片段。由于项目默认 chunk_size 为 500、chunk_overlap 为 50，本文档会被切成多个片段，适合测试多 chunk 召回。

如果查询“Milvus 的部署形态有哪些”，理想命中片段应包含 Lite、Standalone、Distributed。

如果查询“local_rag 节点如何利用知识库”，理想命中片段应包含上传文件、文本切块、生成向量、写入 collection、检索相关证据等描述。

如果查询“为什么 127.0.0.1:19530 很重要”，理想命中片段应说明后端 Python 进程需要通过该地址连接 Docker Desktop 中暴露出来的 Milvus 服务。
