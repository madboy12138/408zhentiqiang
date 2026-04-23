<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ConnectionStatusPill from '../components/agent/ConnectionStatusPill.vue'
import MessageItem from '../components/agent/MessageItem.vue'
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
  reconnectAgentStream,
  sendErrorText,
  sendInlineText,
  sending,
  stopInlineTurn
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

async function onChipSelect(chip) {
  const text = String(chip?.value || chip?.label || '').trim()
  if (!text || sending.value || hasInProgressTurn.value) return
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
          <span>最后事件 ID：{{ lastEventId || '--' }}</span>
        </p>
      </div>
      <div class="header-actions">
        <button type="button" class="ghost-btn" :disabled="threadLoading || !isLoggedIn" @click="reconnectAgentStream">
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
          <ConnectionStatusPill
            :status="connectionStatus"
            :detail="connectionDetailRef"
            :is-logged-in="isLoggedIn"
            active-fallback="等待追问事件流"
          />
        </div>

        <div ref="feedRef" class="message-feed">
          <p v-if="threadErrorText" class="inline-error">{{ threadErrorText }}</p>

          <div v-if="!messages.length" class="empty-state">
            <p class="empty-title">可以开始追问</p>
            <p class="empty-body">
              {{ contextSnapshot?.source === 'home' ? '这次对话会结合首页学习状态回答。' : '这次对话会围绕当前题目上下文回答。' }}
            </p>
          </div>

          <MessageItem
            v-for="message in messages"
            :key="message.id"
            :message="message"
            @select-chip="onChipSelect"
            @close-followup="backToQuestion"
          />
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
  color: var(--agent-ink);
  background:
    radial-gradient(circle at 18% 12%, rgba(29, 158, 117, 0.055), transparent 32%),
    linear-gradient(180deg, var(--agent-paper) 0%, var(--agent-paper-2) 100%);
  font-family: var(--agent-font-body);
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
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.35rem;
  line-height: 1.35;
  letter-spacing: -0.01em;
}

.eyebrow,
.panel-kicker {
  margin: 0;
  font-size: 0.76rem;
  font-weight: 700;
  font-family: var(--agent-font-mono);
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--agent-video);
}

.subline {
  margin: 0.45rem 0 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem 1rem;
  font-size: 0.9rem;
  color: var(--agent-ink-3);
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
  border-radius: 999px;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.ghost-btn {
  border: 1px solid var(--agent-line);
  background: var(--agent-white);
  color: var(--agent-ink);
}

.primary-btn {
  border: 1px solid rgba(29, 158, 117, 0.24);
  background: var(--agent-video);
  color: var(--agent-white);
}

.ghost-btn:disabled,
.primary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.panel {
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-lg);
  background: var(--agent-white);
  box-shadow: var(--agent-shadow-soft);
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
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.05rem;
  line-height: 1.3;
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
  color: var(--agent-ink-3);
  text-align: center;
  border: 1px dashed color-mix(in srgb, var(--agent-line) 70%, var(--agent-ink-4));
  border-radius: var(--agent-radius-md);
  background: var(--agent-paper);
}

.empty-title {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 700;
  color: var(--agent-ink);
}

.empty-body {
  margin: 0;
}

.stop-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border-radius: 999px;
  border: 1px solid rgba(226, 75, 74, 0.28);
  background: var(--agent-alert-bg);
  color: var(--agent-alert);
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.stop-btn:hover:not(:disabled) {
  background: color-mix(in srgb, var(--agent-alert-bg) 74%, var(--agent-alert));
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
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-md);
  background: var(--agent-paper);
  color: var(--agent-ink);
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
  color: var(--agent-ink-3);
  font-size: 0.82rem;
}

.inline-error {
  margin: 0;
  padding: 0.72rem 0.78rem;
  border-radius: var(--agent-radius-sm);
  background: var(--agent-alert-bg);
  color: var(--agent-alert);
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

  .message-feed {
    max-height: none;
  }
}
</style>
