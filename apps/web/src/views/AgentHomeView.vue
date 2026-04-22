<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import MessageItem from '../components/agent/MessageItem.vue'
import { useAgentHomePage } from '../composables/agent/useAgentHomePage'

const {
  agentHomeStore,
  disconnectAgentStream,
  homeComposerErrorText,
  homeComposerSending,
  isLoggedIn,
  openLoginDialog,
  reconnectAgentStream,
  sendHomeComposerText,
  startPracticeTask,
  startReviewTask,
  submitCardAction,
  userAccount,
  userName
} = useAgentHomePage()

const threadLoading = agentHomeStore.threadLoading
const threadErrorText = agentHomeStore.threadErrorText
const thread = agentHomeStore.thread
const messages = agentHomeStore.messages
const connectionStatus = agentHomeStore.connectionStatus
const connectionDetailRef = agentHomeStore.connectionDetail
const lastEventId = agentHomeStore.lastEventId
const currentUserId = agentHomeStore.currentUserId

const feedRef = ref(null)
const composerDraftText = ref('')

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
  return connectionDetailRef.value || (isLoggedIn.value ? '等待工作台事件流' : '未登录')
})

const threadLabel = computed(() => {
  if (!thread.value?.id) return '未创建'
  return `${thread.value.kind || 'home'} · ${String(thread.value.id).slice(0, 8)}`
})

const canSendHomeQuestion = computed(() => {
  return Boolean(composerDraftText.value.trim()) &&
    !homeComposerSending.value &&
    !threadLoading.value &&
    isLoggedIn.value &&
    Boolean(thread.value?.id)
})

async function scrollFeedToBottom() {
  await nextTick()
  const el = feedRef.value
  if (!el) return
  el.scrollTop = el.scrollHeight
}

async function sendHomeQuestion() {
  if (!canSendHomeQuestion.value) return
  const text = composerDraftText.value.trim()
  composerDraftText.value = ''
  try {
    await sendHomeComposerText(text)
  } catch {
    composerDraftText.value = text
  }
}

function onComposerKeydown(event) {
  if (event.key !== 'Enter' || event.shiftKey) return
  event.preventDefault()
  void sendHomeQuestion()
}

watch(() => messages.value.length, () => void scrollFeedToBottom())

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
  <div class="agent-page">
    <header class="agent-header">
      <div class="header-copy">
        <p class="eyebrow">Agent</p>
        <h1>Agent 工作台</h1>
        <p class="subline">
          <span>当前账号：{{ isLoggedIn ? `${userName} · ${userAccount}` : '未登录' }}</span>
          <span>线程：{{ threadLabel }}</span>
        </p>
      </div>

      <div class="header-actions">
        <button v-if="!isLoggedIn" type="button" class="ghost-btn" @click="openLoginDialog">登录</button>
        <button v-else type="button" class="ghost-btn" :disabled="threadLoading" @click="reconnectAgentStream">
          {{ threadLoading ? '准备中' : '重连' }}
        </button>
      </div>
    </header>

    <main class="agent-grid">
      <section class="panel feed-panel">
        <div class="panel-head">
          <div>
            <p class="panel-kicker">消息流</p>
            <h2>Home thread</h2>
          </div>
          <div class="status-group">
            <span class="status-pill" :data-tone="connectionTone">{{ connectionLabel }}</span>
            <span class="status-detail">{{ connectionDetail }}</span>
          </div>
        </div>

        <div ref="feedRef" class="message-feed">
          <p v-if="threadErrorText" class="inline-error">{{ threadErrorText }}</p>

          <div v-if="!messages.length" class="empty-state">
            <p class="empty-title">等待首条消息</p>
            <p class="empty-body">登录后会自动创建或复用 home thread，并连接事件流。</p>
          </div>

          <article
            v-for="message in messages"
            :key="message.id"
            class="message-row"
            :data-role="message.role"
          >
            <MessageItem
              :message="message"
              :submit-card-action="submitCardAction"
              :start-practice-task="startPracticeTask"
              :start-review-task="startReviewTask"
            />
          </article>
        </div>
      </section>

      <aside class="panel side-panel">
        <div class="panel-head compact">
          <div>
            <p class="panel-kicker">连接</p>
            <h2>运行状态</h2>
          </div>
        </div>

        <dl class="meta-list">
          <div>
            <dt>线程加载</dt>
            <dd>{{ threadLoading ? '进行中' : '完成' }}</dd>
          </div>
          <div>
            <dt>最后事件 ID</dt>
            <dd>{{ lastEventId || '--' }}</dd>
          </div>
          <div>
            <dt>当前用户 ID</dt>
            <dd>{{ currentUserId || '--' }}</dd>
          </div>
          <div>
            <dt>事件流详情</dt>
            <dd>{{ connectionDetailRef || '--' }}</dd>
          </div>
        </dl>

        <div class="panel-actions">
          <button type="button" class="ghost-btn" @click="openLoginDialog">打开登录</button>
          <button type="button" class="ghost-btn" @click="reconnectAgentStream">重新连接</button>
        </div>
      </aside>
    </main>

    <form class="home-composer" @submit.prevent="sendHomeQuestion">
      <div class="home-composer-inner">
        <p v-if="homeComposerErrorText" class="composer-error">{{ homeComposerErrorText }}</p>
        <textarea
          v-model="composerDraftText"
          rows="1"
          aria-label="向 Agent 提问"
          placeholder="向 Agent 提问..."
          :disabled="homeComposerSending || threadLoading || !isLoggedIn"
          @keydown="onComposerKeydown"
        ></textarea>
        <button type="submit" class="primary-btn" :disabled="!canSendHomeQuestion">
          {{ homeComposerSending ? '发送中' : '发送' }}
        </button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.agent-page {
  min-height: 100vh;
  min-height: 100dvh;
  padding: 1.1rem 1.1rem 7.5rem;
  color: #0f172a;
  background:
    linear-gradient(180deg, rgba(248, 250, 252, 0.96) 0%, rgba(241, 245, 249, 0.98) 100%);
}

.agent-header,
.agent-grid {
  width: min(1200px, 100%);
  margin: 0 auto;
}

.agent-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.85rem 0 1rem;
}

.header-copy h1 {
  margin: 0.15rem 0 0;
  font-size: 1.65rem;
  line-height: 1.15;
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
  font-size: 0.92rem;
  color: #475569;
}

.header-actions,
.panel-actions {
  display: flex;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.ghost-btn {
  border: 1px solid rgba(148, 163, 184, 0.3);
  background: rgba(255, 255, 255, 0.8);
  color: #0f172a;
  min-height: 2.55rem;
  padding: 0 0.95rem;
  border-radius: 8px;
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease, transform 0.2s ease;
}

.ghost-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  border-color: rgba(59, 130, 246, 0.35);
  background: #ffffff;
}

.ghost-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.primary-btn {
  border: 1px solid rgba(37, 99, 235, 0.2);
  background: #2563eb;
  color: #ffffff;
  min-height: 2.7rem;
  padding: 0 1rem;
  border-radius: 8px;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.agent-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.7fr) minmax(280px, 0.9fr);
  gap: 0.9rem;
  align-items: start;
}

.panel {
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.78);
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.05);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
}

.feed-panel,
.side-panel {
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
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 700;
  border: 1px solid transparent;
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
  min-height: 28rem;
  max-height: calc(100vh - 12rem);
  overflow: auto;
  display: grid;
  gap: 0.7rem;
  padding-right: 0.2rem;
}

.empty-state {
  display: grid;
  gap: 0.25rem;
  align-content: center;
  min-height: 16rem;
  color: #64748b;
  text-align: center;
  border: 1px dashed rgba(148, 163, 184, 0.22);
  border-radius: 8px;
  background: rgba(248, 250, 252, 0.7);
}

.empty-title {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 700;
  color: #334155;
}

.empty-body {
  margin: 0;
  font-size: 0.88rem;
}

.inline-error {
  margin: 0;
  padding: 0.8rem 0.9rem;
  border-radius: 8px;
  background: #fef2f2;
  color: #991b1b;
  font-size: 0.88rem;
}

.message-row {
  padding: 0.15rem 0;
}

.message-row[data-role='assistant'] {
  color: #0f172a;
}

.meta-list {
  display: grid;
  gap: 0.7rem;
  margin: 0;
}

.meta-list > div {
  display: grid;
  gap: 0.18rem;
  padding: 0.75rem 0.8rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: rgba(248, 250, 252, 0.86);
}

.meta-list dt {
  font-size: 0.78rem;
  color: #64748b;
}

.meta-list dd {
  margin: 0;
  font-size: 0.92rem;
  color: #0f172a;
  word-break: break-word;
}

.side-panel {
  display: grid;
  gap: 0.85rem;
}

.home-composer {
  position: fixed;
  z-index: 30;
  right: 0;
  bottom: 0;
  left: 0;
  padding: 0.75rem 1.1rem calc(0.75rem + env(safe-area-inset-bottom));
  border-top: 1px solid rgba(148, 163, 184, 0.18);
  background: rgba(248, 250, 252, 0.92);
  box-shadow: 0 -12px 36px rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
}

.home-composer-inner {
  width: min(1200px, 100%);
  margin: 0 auto;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 0.65rem;
}

.home-composer textarea {
  width: 100%;
  max-height: 8rem;
  min-height: 2.7rem;
  resize: vertical;
  padding: 0.72rem 0.8rem;
  border: 1px solid rgba(148, 163, 184, 0.32);
  border-radius: 8px;
  background: #ffffff;
  color: #0f172a;
  font: inherit;
  font-size: 0.95rem;
  line-height: 1.45;
}

.home-composer textarea:focus {
  outline: none;
  border-color: rgba(37, 99, 235, 0.45);
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
}

.home-composer textarea:disabled {
  opacity: 0.62;
}

.composer-error {
  grid-column: 1 / -1;
  margin: 0;
  padding: 0.65rem 0.75rem;
  border-radius: 8px;
  background: #fef2f2;
  color: #991b1b;
  font-size: 0.86rem;
}

.panel-head.compact {
  margin-bottom: 0;
}

@media (max-width: 960px) {
  .agent-header {
    flex-direction: column;
  }

  .agent-grid {
    grid-template-columns: 1fr;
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

  .home-composer-inner {
    grid-template-columns: 1fr;
  }

  .home-composer .primary-btn {
    width: 100%;
  }
}
</style>
