<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CardPart from '../components/agent/parts/CardPart.vue'
import FollowupActionsBar from '../components/agent/parts/FollowupActionsBar.vue'
import MarkdownPart from '../components/agent/parts/MarkdownPart.vue'
import ToolCallPart from '../components/agent/parts/ToolCallPart.vue'
import { useAgentInlinePage } from '../composables/agent/useAgentInlinePage'

const route = useRoute()
const router = useRouter()
const routeThreadId = computed(() => String(route.params.threadId || '').trim())

const {
  agentInlineStore,
  cancelErrorText,
  cancelling,
  disconnectAgentStream,
  isLoggedIn,
  openLoginDialog,
  reconnectAgentStream,
  sendErrorText,
  sendInlineText,
  sending,
  stopInlineTurn,
  userAccount,
  userName
} = useAgentInlinePage(routeThreadId)

const threadLoading = agentInlineStore.threadLoading
const threadErrorText = agentInlineStore.threadErrorText
const messages = agentInlineStore.messages
const contextSnapshot = agentInlineStore.contextSnapshot
const connectionStatus = agentInlineStore.connectionStatus
const connectionDetailRef = agentInlineStore.connectionDetail
const lastEventId = agentInlineStore.lastEventId
const hasInProgressTurn = agentInlineStore.hasInProgressTurn
const cancellationRequested = computed(() => {
  return messages.value.some((message) => message.role === 'assistant' && message.status === 'cancelling')
})

const feedRef = ref(null)
const draftText = ref('')

const connectionLabel = computed(() => {
  const statusMap = {
    connected: '已连接',
    connecting: '连接中',
    disconnected: '已断开',
    error: '连接错误',
    idle: '空闲',
    reconnecting: '重连中'
  }
  return statusMap[connectionStatus.value] || '空闲'
})

const connectionTone = computed(() => {
  const toneMap = {
    connected: 'success',
    connecting: 'warning',
    disconnected: 'muted',
    error: 'danger',
    idle: 'muted',
    reconnecting: 'warning'
  }
  return toneMap[connectionStatus.value] || 'muted'
})

const connectionDetail = computed(() => {
  return connectionDetailRef.value || (isLoggedIn.value ? '等待追问事件流' : '未登录')
})

const titleText = computed(() => {
  if (contextSnapshot.value?.source === 'home') return '自由追问'
  const stem = String(contextSnapshot.value?.stem || '').trim()
  if (!stem) return '题目追问'
  return stem.length > 48 ? `${stem.slice(0, 48)}...` : stem
})

const contextMeta = computed(() => {
  const snapshot = contextSnapshot.value || {}
  if (snapshot.source === 'home') {
    return `Home · ${routeThreadId.value.slice(0, 8)}`
  }
  const parts = [
    snapshot.source === 'review' ? 'Review' : 'Practice',
    snapshot.section,
    snapshot.question_uid
  ].filter(Boolean)
  return parts.join(' · ') || `inline · ${routeThreadId.value.slice(0, 8)}`
})

const canSend = computed(() => {
  return Boolean(draftText.value.trim()) && !sending.value && !hasInProgressTurn.value && isLoggedIn.value
})

const composerPlaceholder = computed(() => {
  return contextSnapshot.value?.source === 'home' ? '继续问 Agent...' : '继续问这道题...'
})

async function scrollFeedToBottom() {
  await nextTick()
  const el = feedRef.value
  if (!el) return
  el.scrollTop = el.scrollHeight
}

function backToQuestion() {
  router.back()
}

async function sendMessage() {
  if (!canSend.value) return
  const text = draftText.value.trim()
  draftText.value = ''
  try {
    await sendInlineText(text)
    await scrollFeedToBottom()
  } catch {
    draftText.value = text
  }
}

async function stopReply() {
  if (!hasInProgressTurn.value || cancelling.value || cancellationRequested.value) return
  await stopInlineTurn()
}

function onComposerKeydown(event) {
  if (event.key !== 'Enter' || event.shiftKey) return
  event.preventDefault()
  void sendMessage()
}

watch(
  () => messages.value.map((message) => {
    const toolState = (message.parts || [])
      .filter((part) => part.type === 'tool_call')
      .map((part) => `${part.tool_call_id}:${part.status}:${part.duration_ms ?? ''}`)
      .join(',')
    const cardState = (message.parts || [])
      .filter((part) => part.type === 'card')
      .map((part) => `${part.card_id}:${part.state}:${part.actions?.length ?? 0}`)
      .join(',')
    return `${message.id}:${message.text}:${message.parts.length}:${message.status}:${toolState}:${cardState}`
  }).join('|'),
  () => void scrollFeedToBottom()
)

onMounted(() => {
  if (!isLoggedIn.value) {
    openLoginDialog()
  }
})

onBeforeUnmount(() => {
  disconnectAgentStream()
})
</script>

<template>
  <div class="agent-inline-page">
    <header class="inline-header">
      <button type="button" class="ghost-btn back-btn" @click="backToQuestion">
        {{ contextSnapshot?.source === 'home' ? '返回首页' : '返回题目' }}
      </button>
      <div class="header-copy">
        <p class="eyebrow">{{ contextMeta }}</p>
        <h1>{{ titleText }}</h1>
        <p class="subline">
          <span>当前账号：{{ isLoggedIn ? `${userName} · ${userAccount}` : '未登录' }}</span>
          <span>最后事件 ID：{{ lastEventId || '--' }}</span>
        </p>
      </div>
      <div class="header-actions">
        <button v-if="!isLoggedIn" type="button" class="ghost-btn" @click="openLoginDialog">登录</button>
        <button v-else type="button" class="ghost-btn" :disabled="threadLoading" @click="reconnectAgentStream">
          {{ threadLoading ? '准备中' : '重连' }}
        </button>
      </div>
    </header>

    <main class="inline-shell">
      <section class="panel feed-panel">
        <div class="panel-head">
          <div>
            <p class="panel-kicker">Inline Agent</p>
            <h2>题目追问</h2>
          </div>
          <div class="status-group">
            <span class="status-pill" :data-tone="connectionTone">{{ connectionLabel }}</span>
            <span class="status-detail">{{ connectionDetail }}</span>
          </div>
        </div>

        <div ref="feedRef" class="message-feed">
          <p v-if="threadErrorText" class="inline-error">{{ threadErrorText }}</p>

          <div v-if="!messages.length" class="empty-state">
            <p class="empty-title">可以开始追问</p>
            <p class="empty-body">
              {{ contextSnapshot?.source === 'home' ? '这次对话会结合首页学习状态回答。' : '这次对话会围绕当前题目上下文回答。' }}
            </p>
          </div>

          <article
            v-for="message in messages"
            :key="message.id"
            class="message-row"
            :data-role="message.role"
          >
            <div class="message-bubble">
              <p class="message-role">{{ message.role === 'assistant' ? 'Agent' : '你' }}</p>
              <template v-for="(part, index) in message.parts" :key="`${message.id}-${part.type}-${index}`">
                <pre v-if="message.role === 'user' && part.type === 'text'" class="user-text">{{ part.text }}</pre>
                <MarkdownPart v-else-if="part.type === 'text'" :text="part.text" />
                <CardPart v-else-if="part.type === 'card'" :part="part" />
                <ToolCallPart v-else-if="part.type === 'tool_call'" :part="part" />
                <FollowupActionsBar
                  v-else-if="part.type === 'followup_actions'"
                  :actions="part.actions"
                  :message-text="message.text"
                  @close="backToQuestion"
                />
                <p v-else-if="part.type === 'error'" class="inline-error">{{ part.message }}</p>
              </template>
              <span v-if="message.role === 'assistant' && message.status === 'streaming'" class="typing-dot">回复中...</span>
              <span v-else-if="message.role === 'assistant' && message.status === 'cancelling'" class="typing-dot">正在停止...</span>
              <span v-else-if="message.role === 'assistant' && message.status === 'cancelled'" class="cancelled-tag">已停止</span>
            </div>
          </article>
        </div>

        <form class="composer" @submit.prevent="sendMessage">
          <p v-if="sendErrorText" class="inline-error">{{ sendErrorText }}</p>
          <p v-if="cancelErrorText" class="inline-error">{{ cancelErrorText }}</p>
          <textarea
            v-model="draftText"
            rows="3"
            :placeholder="composerPlaceholder"
            :disabled="sending || hasInProgressTurn || !isLoggedIn"
            @keydown="onComposerKeydown"
          ></textarea>
          <div class="composer-actions">
            <span>{{ hasInProgressTurn ? (cancellationRequested ? '正在停止回复' : '正在回复，可点击右侧按钮停止') : 'Enter 发送，Shift+Enter 换行' }}</span>
            <button
              v-if="hasInProgressTurn"
              type="button"
              class="stop-btn"
              :disabled="cancelling || cancellationRequested"
              @click="stopReply"
            >
              {{ cancelling || cancellationRequested ? '停止中...' : '停止回复' }}
            </button>
            <button v-else type="submit" class="primary-btn" :disabled="!canSend">
              {{ sending ? '发送中...' : '发送' }}
            </button>
          </div>
        </form>
      </section>
    </main>
  </div>
</template>

<style scoped>
.agent-inline-page {
  min-height: 100vh;
  min-height: 100dvh;
  padding: 1.1rem;
  color: #0f172a;
  background: #f8fafc;
}

.inline-header,
.inline-shell {
  width: min(920px, 100%);
  margin: 0 auto;
}

.inline-header {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: start;
  gap: 0.85rem;
  padding: 0.85rem 0 1rem;
}

.header-copy {
  min-width: 0;
}

.header-copy h1 {
  margin: 0.15rem 0 0;
  font-size: 1.35rem;
  line-height: 1.35;
  letter-spacing: 0;
}

.eyebrow,
.panel-kicker {
  margin: 0;
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0;
  text-transform: uppercase;
  color: #64748b;
}

.subline {
  margin: 0.45rem 0 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem 1rem;
  font-size: 0.9rem;
  color: #475569;
}

.header-actions {
  display: flex;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.ghost-btn,
.primary-btn {
  min-height: 2.45rem;
  padding: 0 0.9rem;
  border-radius: 8px;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.ghost-btn {
  border: 1px solid rgba(148, 163, 184, 0.3);
  background: #ffffff;
  color: #0f172a;
}

.primary-btn {
  border: 1px solid rgba(37, 99, 235, 0.2);
  background: #2563eb;
  color: #ffffff;
}

.ghost-btn:disabled,
.primary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.panel {
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.05);
}

.feed-panel {
  padding: 1rem;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.9rem;
  margin-bottom: 0.85rem;
}

.panel-head h2 {
  margin: 0.1rem 0 0;
  font-size: 1.05rem;
  line-height: 1.3;
}

.status-group {
  display: grid;
  justify-items: end;
  gap: 0.25rem;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  min-height: 1.75rem;
  padding: 0 0.55rem;
  border: 1px solid transparent;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 700;
}

.status-pill[data-tone='success'] {
  color: #166534;
  background: #f0fdf4;
  border-color: rgba(34, 197, 94, 0.2);
}

.status-pill[data-tone='warning'] {
  color: #92400e;
  background: #fffbeb;
  border-color: rgba(245, 158, 11, 0.22);
}

.status-pill[data-tone='danger'] {
  color: #991b1b;
  background: #fef2f2;
  border-color: rgba(239, 68, 68, 0.18);
}

.status-pill[data-tone='muted'] {
  color: #475569;
  background: #f8fafc;
  border-color: rgba(148, 163, 184, 0.18);
}

.status-detail {
  max-width: 22rem;
  font-size: 0.82rem;
  color: #64748b;
  text-align: right;
}

.message-feed {
  min-height: 24rem;
  max-height: calc(100vh - 16rem);
  overflow: auto;
  display: grid;
  gap: 0.7rem;
  padding-right: 0.2rem;
}

.empty-state {
  display: grid;
  gap: 0.25rem;
  align-content: center;
  min-height: 15rem;
  color: #64748b;
  text-align: center;
  border: 1px dashed rgba(148, 163, 184, 0.22);
  border-radius: 8px;
  background: #f8fafc;
}

.empty-title {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 700;
  color: #334155;
}

.empty-body {
  margin: 0;
}

.message-row {
  display: flex;
}

.message-row[data-role='user'] {
  justify-content: flex-end;
}

.message-row[data-role='assistant'] {
  justify-content: flex-start;
}

.message-bubble {
  display: grid;
  gap: 0.55rem;
  width: min(760px, 92%);
  padding: 0.8rem 0.9rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: #ffffff;
}

.message-row[data-role='user'] .message-bubble {
  width: min(680px, 86%);
  background: #eff6ff;
  border-color: rgba(37, 99, 235, 0.16);
}

.message-role {
  margin: 0;
  color: #64748b;
  font-size: 0.74rem;
  font-weight: 800;
  text-transform: uppercase;
}

.user-text {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  color: #0f172a;
  font-family: inherit;
  font-size: 0.93rem;
  line-height: 1.6;
}

.typing-dot {
  color: #64748b;
  font-size: 0.82rem;
}

.cancelled-tag {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  padding: 0 0.55rem;
  min-height: 1.55rem;
  border-radius: 999px;
  background: #f1f5f9;
  color: #475569;
  font-size: 0.78rem;
  font-weight: 700;
}

.stop-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border-radius: 8px;
  border: 1px solid rgba(220, 38, 38, 0.3);
  background: #fee2e2;
  color: #991b1b;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.stop-btn:hover:not(:disabled) {
  background: #fecaca;
}

.stop-btn:disabled {
  cursor: not-allowed;
  opacity: 0.62;
}

.composer {
  display: grid;
  gap: 0.6rem;
  margin-top: 0.85rem;
}

.composer textarea {
  width: 100%;
  min-height: 5rem;
  resize: vertical;
  padding: 0.75rem 0.8rem;
  border: 1px solid rgba(148, 163, 184, 0.3);
  border-radius: 8px;
  color: #0f172a;
  font: inherit;
  line-height: 1.5;
}

.composer textarea:disabled {
  opacity: 0.62;
}

.composer-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  color: #64748b;
  font-size: 0.82rem;
}

.inline-error {
  margin: 0;
  padding: 0.72rem 0.78rem;
  border-radius: 8px;
  background: #fef2f2;
  color: #991b1b;
  font-size: 0.86rem;
}

@media (max-width: 720px) {
  .inline-header {
    grid-template-columns: 1fr;
  }

  .panel-head,
  .composer-actions {
    flex-direction: column;
    align-items: stretch;
  }

  .status-group {
    justify-items: start;
  }

  .status-detail {
    text-align: left;
  }

  .message-feed {
    max-height: none;
  }

  .message-bubble,
  .message-row[data-role='user'] .message-bubble {
    width: 100%;
  }
}
</style>
