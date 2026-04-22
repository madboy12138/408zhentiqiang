<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MessageItem from '../components/agent/MessageItem.vue'
import { useAgentReviewPage } from '../composables/agent/useAgentReviewPage'
import { useAgentReviewStore } from '../stores/useAgentReviewStore'

const route = useRoute()
const router = useRouter()
const routeThreadId = computed(() => String(route.params.threadId || '').trim())
const reviewStore = useAgentReviewStore()

const {
  agentReviewStore,
  disconnectAgentStream,
  isLoggedIn,
  openLoginDialog,
  reconnectAgentStream,
  submitCardAction,
  userAccount,
  userName
} = useAgentReviewPage(routeThreadId, reviewStore)

const threadLoading = agentReviewStore.threadLoading
const threadErrorText = agentReviewStore.threadErrorText
const messages = agentReviewStore.messages
const connectionStatus = agentReviewStore.connectionStatus
const connectionDetailRef = agentReviewStore.connectionDetail
const lastEventId = agentReviewStore.lastEventId

const feedRef = ref(null)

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
  return connectionDetailRef.value || (isLoggedIn.value ? '等待复习事件流' : '未登录')
})

const threadLabel = computed(() => {
  if (!routeThreadId.value) return '未指定'
  return `review · ${routeThreadId.value.slice(0, 8)}`
})

async function scrollFeedToBottom() {
  await nextTick()
  const el = feedRef.value
  if (!el) return
  el.scrollTop = el.scrollHeight
}

function backToHome() {
  void router.push('/agent')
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
  <div class="agent-review-page">
    <header class="review-header">
      <div class="header-copy">
        <p class="eyebrow">Review</p>
        <h1>错题复习</h1>
        <p class="subline">
          <span>当前账号：{{ isLoggedIn ? `${userName} · ${userAccount}` : '未登录' }}</span>
          <span>线程：{{ threadLabel }}</span>
        </p>
      </div>

      <div class="header-actions">
        <button type="button" class="ghost-btn" @click="backToHome">返回首页</button>
        <button v-if="!isLoggedIn" type="button" class="ghost-btn" @click="openLoginDialog">登录</button>
        <button v-else type="button" class="ghost-btn" :disabled="threadLoading" @click="reconnectAgentStream">
          {{ threadLoading ? '准备中' : '重连' }}
        </button>
      </div>
    </header>

    <main class="review-shell">
      <section class="panel feed-panel">
        <div class="panel-head">
          <div>
            <p class="panel-kicker">消息流</p>
            <h2>Review thread</h2>
          </div>
          <div class="status-group">
            <span class="status-pill" :data-tone="connectionTone">{{ connectionLabel }}</span>
            <span class="status-detail">{{ connectionDetail }}</span>
          </div>
        </div>

        <div ref="feedRef" class="message-feed">
          <p v-if="threadErrorText" class="inline-error">{{ threadErrorText }}</p>

          <div v-if="!messages.length" class="empty-state">
            <p class="empty-title">等待复习题</p>
            <p class="empty-body">事件流连接后会回放当前 review thread。</p>
          </div>

          <article
            v-for="message in messages"
            :key="message.id"
            class="message-row"
            :data-role="message.role"
          >
            <MessageItem :message="message" :submit-card-action="submitCardAction" />
          </article>
        </div>

        <p class="event-id">最后事件 ID：{{ lastEventId || '--' }}</p>
      </section>
    </main>
  </div>
</template>

<style scoped>
.agent-review-page {
  min-height: 100vh;
  min-height: 100dvh;
  padding: 1.1rem;
  color: #0f172a;
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.96) 0%, rgba(241, 245, 249, 0.98) 100%);
}

.review-header,
.review-shell {
  width: min(920px, 100%);
  margin: 0 auto;
}

.review-header {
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

.header-actions {
  display: flex;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.ghost-btn {
  min-height: 2.55rem;
  padding: 0 0.95rem;
  border: 1px solid rgba(148, 163, 184, 0.3);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.8);
  color: #0f172a;
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
}

.ghost-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.panel {
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.78);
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

.status-detail,
.event-id {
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

.empty-body,
.event-id {
  margin: 0;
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

@media (max-width: 720px) {
  .review-header {
    flex-direction: column;
  }

  .panel-head {
    flex-direction: column;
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
}
</style>
