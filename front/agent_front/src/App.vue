<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'

type StreamEvent = {
  type: 'status' | 'phase' | 'route' | 'final' | 'error'
  message?: string
  final?: string
  node?: string
}

type TimelineItem = {
  id: string
  node: string
  message: string
  status: 'running' | 'done' | 'error'
}

type KnowledgeFileResult = {
  filename: string
  ok: boolean
  chunks: number
  source?: string | null
  error?: string | null
}

type KnowledgeUploadResponse = {
  uploaded_count: number
  success_count: number
  failed_count: number
  total_chunks: number
  files: KnowledgeFileResult[]
}

type KnowledgePreflightFileResult = {
  filename: string
  ok: boolean
  size_bytes: number
  estimated_chunks: number
  content_sha256?: string | null
  duplicate?: boolean | null
  duplicate_check: string
  error?: string | null
}

type KnowledgePreflightResponse = {
  file_count: number
  accepted_count: number
  rejected_count: number
  estimated_total_chunks: number
  files: KnowledgePreflightFileResult[]
}

type KnowledgeStatusResponse = {
  initialized: boolean
  collection_name: string
  supported_extensions: string[]
  max_file_size_mb: number
  chunk_size: number
  chunk_overlap: number
}

type PromptGroup = {
  title: string
  icon: string
  prompts: string[]
}

const promptGroups: PromptGroup[] = [
  {
    title: '知识库问答',
    icon: '⌕',
    prompts: ['Milvus 在 RAG 系统中主要承担什么角色？', 'local_rag 节点如何利用知识库？'],
  },
  {
    title: '方案对比',
    icon: '▦',
    prompts: ['对比纯大模型直答、RAG + Agent、多 Agent 协作三种方案。', '分析企业知识库 Agent 平台的适用场景。'],
  },
  {
    title: '调研报告',
    icon: '☰',
    prompts: ['调研企业知识库 Agent 平台市场，按规模、竞品、收费模式输出。', '把上线 DeepResearch MVP 拆成两周计划。'],
  },
  {
    title: '验证排障',
    icon: '◇',
    prompts: ['如何验证 Milvus 中的文档已经被本项目检索？', '分析本地 RAG 没有命中文档的可能原因。'],
  },
]

const nodeLabels: Record<string, string> = {
  intent: '意图识别',
  direct_answer: '快速回答',
  plan: '任务规划',
  web_search: '网页检索',
  local_rag: '本地 RAG',
  deep_dive: '证据评估',
  analyze: '结论分析',
  reflect: '反思补搜',
  write: '报告写作',
}

const query = ref('')
const userId = ref('demo_user')
const threadId = ref('demo_thread')
const tenantId = ref('demo_tenant')
const maxIterations = ref(2)
const enableMemory = ref(false)
const loading = ref(false)
const uploadLoading = ref(false)
const errorMessage = ref('')
const uploadMessage = ref('')
const finalReport = ref('')
const routeMessage = ref('')
const timeline = ref<TimelineItem[]>([])
const selectedFiles = ref<File[]>([])
const uploadResult = ref<KnowledgeUploadResponse | null>(null)
const preflightResult = ref<KnowledgePreflightResponse | null>(null)
const knowledgeStatus = ref<KnowledgeStatusResponse | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)
const reportRef = ref<HTMLElement | null>(null)

const citationIds = computed(() => {
  const matches = finalReport.value.match(/\[(WEB|LOC)\d+_\d+-\d+\]/g) || []
  return Array.from(new Set(matches))
})

const canSubmit = computed(() => query.value.trim().length > 0 && !loading.value)
const canUpload = computed(() => selectedFiles.value.length > 0 && !uploadLoading.value)
const latestStep = computed(() => timeline.value.at(-1))
const collectionLabel = computed(() => knowledgeStatus.value?.collection_name || '未连接')

const escapeHtml = (value: string): string =>
  value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')

const renderMarkdown = (markdown: string): string => {
  const lines = markdown.split('\n')
  const html: string[] = []
  let inList = false

  const closeList = () => {
    if (inList) {
      html.push('</ul>')
      inList = false
    }
  }

  for (const raw of lines) {
    const line = raw.trim()
    if (!line) {
      closeList()
      continue
    }
    if (line.startsWith('### ')) {
      closeList()
      html.push(`<h3>${escapeHtml(line.slice(4))}</h3>`)
      continue
    }
    if (line.startsWith('## ')) {
      closeList()
      html.push(`<h2>${escapeHtml(line.slice(3))}</h2>`)
      continue
    }
    if (line.startsWith('# ')) {
      closeList()
      html.push(`<h1>${escapeHtml(line.slice(2))}</h1>`)
      continue
    }
    if (line.startsWith('- ') || line.startsWith('* ')) {
      if (!inList) {
        html.push('<ul>')
        inList = true
      }
      html.push(`<li>${escapeHtml(line.slice(2))}</li>`)
      continue
    }
    closeList()
    html.push(`<p>${escapeHtml(line)}</p>`)
  }
  closeList()

  return html
    .join('')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\[([^[\]]+)\]\((https?:\/\/[^)]+)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>')
}

const pushTimeline = (event: StreamEvent) => {
  const node = event.node || event.type
  const label = nodeLabels[node] || node
  const message = event.message || label
  const last = timeline.value[timeline.value.length - 1]
  if (last && last.node === node && last.message === message) return
  if (last && last.status === 'running') {
    last.status = 'done'
  }
  timeline.value.push({
    id: `${Date.now()}-${timeline.value.length}`,
    node,
    message,
    status: event.type === 'error' ? 'error' : 'running',
  })
}

const usePrompt = (text: string) => {
  query.value = text
  errorMessage.value = ''
}

const resetRun = () => {
  finalReport.value = ''
  routeMessage.value = ''
  errorMessage.value = ''
  timeline.value = []
}

const loadKnowledgeStatus = async () => {
  try {
    const response = await fetch('/api/v1/knowledge/status')
    if (!response.ok) return
    knowledgeStatus.value = (await response.json()) as KnowledgeStatusResponse
  } catch {
    knowledgeStatus.value = null
  }
}

const onFileChange = (event: Event) => {
  const input = event.target as HTMLInputElement
  selectedFiles.value = Array.from(input.files || [])
  uploadMessage.value = ''
  uploadResult.value = null
  preflightResult.value = null
}

const clearSelectedFiles = () => {
  selectedFiles.value = []
  uploadResult.value = null
  preflightResult.value = null
  uploadMessage.value = ''
  if (fileInputRef.value) {
    fileInputRef.value.value = ''
  }
}

const buildKnowledgeFormData = () => {
  const formData = new FormData()
  for (const file of selectedFiles.value) {
    formData.append('files', file)
  }
  formData.append('tenant_id', tenantId.value.trim() || 'default_tenant')
  formData.append('user_id', userId.value.trim() || 'default_user')
  return formData
}

const preflightKnowledgeFiles = async (): Promise<KnowledgePreflightResponse> => {
  const response = await fetch('/api/v1/knowledge/preflight', {
    method: 'POST',
    body: buildKnowledgeFormData(),
  })
  if (!response.ok) {
    throw new Error((await response.text()) || `预检失败：${response.status}`)
  }
  return (await response.json()) as KnowledgePreflightResponse
}

const uploadKnowledgeFiles = async () => {
  if (!canUpload.value) return
  uploadLoading.value = true
  uploadMessage.value = ''
  uploadResult.value = null
  preflightResult.value = null

  try {
    const preflight = await preflightKnowledgeFiles()
    preflightResult.value = preflight
    if (preflight.rejected_count > 0) {
      uploadMessage.value = '预检未通过，请查看文件错误后再入库。'
      return
    }
    const duplicateCount = preflight.files.filter((item) => item.duplicate).length
    const confirmMessage = duplicateCount
      ? `预检通过，预计写入 ${preflight.estimated_total_chunks} 个片段，其中 ${duplicateCount} 个文件可能已存在。确认继续入库？`
      : `预检通过，预计写入 ${preflight.estimated_total_chunks} 个片段。确认入库？`
    if (!window.confirm(confirmMessage)) {
      uploadMessage.value = '已取消入库。'
      return
    }
    const response = await fetch('/api/v1/knowledge/upload', {
      method: 'POST',
      body: buildKnowledgeFormData(),
    })
    if (!response.ok) {
      throw new Error((await response.text()) || `上传失败：${response.status}`)
    }
    uploadResult.value = (await response.json()) as KnowledgeUploadResponse
    uploadMessage.value =
      uploadResult.value.success_count > 0
        ? `入库完成：${uploadResult.value.success_count} 个文件，${uploadResult.value.total_chunks} 个片段。`
        : '未成功入库任何文件，请查看失败原因。'
    await loadKnowledgeStatus()
  } catch (error) {
    uploadMessage.value = error instanceof Error ? error.message : '上传失败'
  } finally {
    uploadLoading.value = false
  }
}

const runResearch = async () => {
  if (!canSubmit.value) return
  loading.value = true
  resetRun()
  pushTimeline({ type: 'status', message: '任务已接收，正在初始化多 Agent 链路' })

  try {
    const response = await fetch('/api/v1/research/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query: query.value.trim(),
        user_id: userId.value.trim() || 'default_user',
        thread_id: threadId.value.trim() || 'default_thread',
        tenant_id: tenantId.value.trim() || 'default_tenant',
        max_iterations: maxIterations.value,
        enable_memory: enableMemory.value,
      }),
    })

    if (!response.ok) {
      throw new Error((await response.text()) || `请求失败：${response.status}`)
    }
    if (!response.body) {
      throw new Error('浏览器不支持流式响应')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parts = buffer.split('\n\n')
      buffer = parts.pop() || ''

      for (const part of parts) {
        if (!part.startsWith('data: ')) continue
        const event = JSON.parse(part.slice(6)) as StreamEvent
        if (event.type === 'status' || event.type === 'phase') {
          pushTimeline(event)
        }
        if (event.type === 'route') {
          routeMessage.value = event.message || ''
          pushTimeline(event)
        }
        if (event.type === 'final') {
          if (timeline.value.at(-1)) timeline.value.at(-1)!.status = 'done'
          finalReport.value = event.final || '任务完成，但没有返回报告正文。'
          await nextTick()
          reportRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
        }
        if (event.type === 'error') {
          throw new Error(event.message || '服务端执行异常')
        }
      }
    }
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '请求失败'
    pushTimeline({ type: 'error', message: errorMessage.value })
  } finally {
    loading.value = false
    if (timeline.value.at(-1)?.status === 'running') {
      timeline.value.at(-1)!.status = 'done'
    }
  }
}

onMounted(loadKnowledgeStatus)
</script>

<template>
  <main class="rag-console">
    <aside class="sidebar">
      <div class="brand-row">
        <span class="brand-mark">DR</span>
        <div class="brand-copy">
          <strong>DeepResearch</strong>
          <small>Cloud Agent</small>
        </div>
        <button class="round-action" type="button" title="新对话" @click="resetRun">＋</button>
      </div>

      <button class="new-chat" type="button" @click="resetRun">
        <span>⊕</span>
        新对话
      </button>

      <section class="side-panel">
        <p class="side-title">本地知识库</p>
        <div class="kb-status">
          <span class="status-dot" :class="{ active: knowledgeStatus?.initialized }"></span>
          <div>
            <strong>{{ collectionLabel }}</strong>
            <small>{{ knowledgeStatus?.initialized ? '已初始化' : '等待首次入库' }}</small>
          </div>
        </div>
        <input
          ref="fileInputRef"
          class="file-input"
          type="file"
          multiple
          accept=".md,.markdown,.txt,text/plain,text/markdown"
          :disabled="uploadLoading"
          @change="onFileChange"
        />
        <div v-if="selectedFiles.length" class="selected-files">
          <span v-for="file in selectedFiles" :key="`${file.name}-${file.size}`">{{ file.name }}</span>
        </div>
        <div class="upload-actions">
          <button class="secondary-action" type="button" :disabled="!canUpload" @click="uploadKnowledgeFiles">
            {{ uploadLoading ? '上传中...' : '上传入库' }}
          </button>
          <button class="ghost-action" type="button" :disabled="uploadLoading || selectedFiles.length === 0" @click="clearSelectedFiles">
            清空
          </button>
        </div>
        <p v-if="knowledgeStatus" class="muted">
          Chunk {{ knowledgeStatus.chunk_size }}/{{ knowledgeStatus.chunk_overlap }} · 单文件 {{ knowledgeStatus.max_file_size_mb }}MB
        </p>
        <p v-if="uploadMessage" class="upload-message">{{ uploadMessage }}</p>
        <div v-if="preflightResult" class="upload-result">
          <article v-for="item in preflightResult.files" :key="`${item.filename}-preflight`" :class="{ failed: !item.ok }">
            <strong>{{ item.filename }}</strong>
            <span>
              {{
                item.ok
                  ? `预检 ${item.estimated_chunks} chunks${item.duplicate ? '，可能重复' : ''}`
                  : item.error
              }}
            </span>
          </article>
        </div>
        <div v-if="uploadResult" class="upload-result">
          <article v-for="item in uploadResult.files" :key="item.filename" :class="{ failed: !item.ok }">
            <strong>{{ item.filename }}</strong>
            <span>{{ item.ok ? `${item.chunks} chunks` : item.error }}</span>
          </article>
        </div>
      </section>

      <div class="sidebar-spacer"></div>

      <div class="user-card">
        <span>U</span>
        <div>
          <strong>{{ userId || 'default_user' }}</strong>
          <small>{{ tenantId || 'default_tenant' }}</small>
        </div>
      </div>
    </aside>

    <section class="workbench">
      <header class="topbar">
        <div>
          <h1>企业级智能调研客服</h1>
          <p>Multi-Agent · Local RAG · Evidence Report</p>
        </div>
        <span class="runtime-pill" :class="{ active: loading }">{{ loading ? 'Running' : 'Ready' }}</span>
      </header>

      <section class="center-scroll">
        <section v-if="!finalReport" class="welcome-panel">
          <div class="hero-icon">⌁</div>
          <h2>欢迎使用本地知识库智能助手</h2>
          <p>直接提问，或从下方场景开始。系统会在需要时调度本地 RAG、网页检索与多 Agent 分析链路。</p>

          <div class="prompt-grid">
            <article v-for="group in promptGroups" :key="group.title" class="prompt-card">
              <div class="prompt-title">
                <span>{{ group.icon }}</span>
                <strong>{{ group.title }}</strong>
              </div>
              <button v-for="item in group.prompts" :key="item" type="button" @click="usePrompt(item)">
                {{ item }}
              </button>
            </article>
          </div>
        </section>

        <section ref="reportRef" class="report-panel" :class="{ visible: finalReport }">
          <div class="report-head">
            <div>
              <p class="eyebrow">Markdown Report</p>
              <h2>最终报告</h2>
            </div>
            <span v-if="routeMessage" class="route-label">{{ routeMessage }}</span>
          </div>
          <article v-if="finalReport" class="markdown-body" v-html="renderMarkdown(finalReport)"></article>
          <article v-else class="empty-report">报告会在调研完成后显示。</article>
          <div v-if="citationIds.length" class="citation-list">
            <strong>检测到的引用 ID</strong>
            <span v-for="id in citationIds" :key="id">{{ id }}</span>
          </div>
        </section>
      </section>

      <form class="composer" @submit.prevent="runResearch">
        <textarea
          v-model="query"
          :disabled="loading"
          placeholder="请输入您的问题，Shift + Enter 换行，Enter 发送"
          @keydown.enter.exact.prevent="runResearch"
        ></textarea>
        <button class="send-button" type="submit" :disabled="!canSubmit" title="发送">
          {{ loading ? '...' : '➤' }}
        </button>
      </form>
      <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>
    </section>

    <aside class="inspector">
      <section class="inspect-card compact">
        <div class="section-head">
          <h2>运行参数</h2>
          <small>Session</small>
        </div>
        <label>
          User ID
          <input v-model="userId" :disabled="loading" />
        </label>
        <label>
          Thread ID
          <input v-model="threadId" :disabled="loading" />
        </label>
        <label>
          Tenant ID
          <input v-model="tenantId" :disabled="loading" />
        </label>
        <label>
          最大迭代次数
          <input v-model.number="maxIterations" type="number" min="1" max="6" :disabled="loading" />
        </label>
        <label class="switch-row">
          <input v-model="enableMemory" type="checkbox" :disabled="loading" />
          启用会话记忆
        </label>
      </section>

      <section class="inspect-card process-card">
        <div class="section-head">
          <h2>Agent 执行过程</h2>
          <small>{{ timeline.length }} steps</small>
        </div>
        <div class="current-step">
          <span class="pulse" :class="{ active: loading }"></span>
          <div>
            <strong>{{ latestStep ? nodeLabels[latestStep.node] || latestStep.node : '等待任务' }}</strong>
            <p>{{ latestStep?.message || '提交问题后显示执行状态。' }}</p>
          </div>
        </div>
        <div class="timeline">
          <article v-if="timeline.length === 0" class="empty-state">暂无执行记录</article>
          <article v-for="item in timeline" :key="item.id" class="timeline-item" :class="item.status">
            <span class="dot"></span>
            <div>
              <strong>{{ nodeLabels[item.node] || item.node }}</strong>
              <p>{{ item.message }}</p>
            </div>
          </article>
        </div>
      </section>
    </aside>
  </main>
</template>
