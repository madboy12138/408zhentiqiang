<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CardWorkspacePanel from '../components/agent/cards/_shared/CardWorkspacePanel.vue'
import ConnectionStatusPill from '../components/agent/ConnectionStatusPill.vue'
import MessageItem from '../components/agent/MessageItem.vue'
import { getCardSummary } from '../components/agent/cards/_shared/cardSummary'
import { resolveCardRenderer } from '../components/agent/cards/registry'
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
  reconnectAgentStream,
  submitCardAction
} = useAgentReviewPage(routeThreadId, reviewStore)

const threadLoading = agentReviewStore.threadLoading
const threadErrorText = agentReviewStore.threadErrorText
const messages = agentReviewStore.messages
const connectionStatus = agentReviewStore.connectionStatus
const connectionDetailRef = agentReviewStore.connectionDetail
const lastEventId = agentReviewStore.lastEventId

const feedRef = ref(null)
const activeWorkspaceCard = ref(null)
const activeWorkspaceMessageId = ref('')
const activeWorkspaceSummary = computed(() => activeWorkspaceCard.value ? getCardSummary(activeWorkspaceCard.value) : null)
const activeWorkspaceRenderer = computed(() => activeWorkspaceCard.value ? resolveCardRenderer(activeWorkspaceCard.value) : null)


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

function openWorkspaceCard(payload) {
  activeWorkspaceCard.value = payload?.card || payload || null
  activeWorkspaceMessageId.value = String(payload?.messageId || '')
  void nextTick(() => {
    if (feedRef.value) feedRef.value.scrollTop = 0
  })
}

function closeWorkspaceCard() {
  const messageId = activeWorkspaceMessageId.value
  activeWorkspaceCard.value = null
  activeWorkspaceMessageId.value = ''
  void nextTick(() => {
    if (!messageId) return
    document.getElementById(`review-message-${messageId}`)?.scrollIntoView({
      behavior: 'smooth',
      block: 'center'
    })
  })
}

async function askCardInHome(card = activeWorkspaceCard.value) {
  const cardId = String(card?.card_id || '').trim()
  const cardType = String(card?.card_type || '').trim()
  if (typeof window !== 'undefined' && cardId) {
    window.sessionStorage.setItem('agent:pending-source-card', JSON.stringify(card))
  }
  await router.push({
    name: 'agent',
    query: {
      exam: String(route.query.exam || '408'),
      ...(cardId ? { source_card_id: cardId } : {}),
      ...(cardType ? { source_card_type: cardType } : {})
    }
  })
}

watch(() => messages.value.length, () => void scrollFeedToBottom())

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
          <span>线程：{{ threadLabel }}</span>
        </p>
      </div>

      <div class="header-actions">
        <button type="button" class="ghost-btn" @click="backToHome">返回首页</button>
        <button type="button" class="ghost-btn" :disabled="threadLoading || !isLoggedIn" @click="reconnectAgentStream">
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
          <ConnectionStatusPill
            :status="connectionStatus"
            :detail="connectionDetailRef"
            :is-logged-in="isLoggedIn"
            active-fallback="等待复习事件流"
          />
        </div>

        <div ref="feedRef" class="message-feed">
          <p v-if="threadErrorText" class="inline-error">{{ threadErrorText }}</p>

          <CardWorkspacePanel
            v-if="activeWorkspaceCard && activeWorkspaceRenderer"
            :card="activeWorkspaceCard"
            :renderer="activeWorkspaceRenderer"
            :summary="activeWorkspaceSummary"
            :submit-action="submitCardAction"
            :ask-current-card="askCardInHome"
            @close="closeWorkspaceCard"
          />

          <div v-else-if="!messages.length" class="empty-state">
            <p class="empty-title">等待复习题</p>
            <p class="empty-body">事件流连接后会回放当前 review thread。</p>
          </div>

          <template v-else>
            <MessageItem
              v-for="message in messages"
              :id="`review-message-${message.id}`"
              :key="message.id"
              :message="message"
              :submit-card-action="submitCardAction"
              workspace-expandable
              :workspace-active-card-id="String(activeWorkspaceCard?.card_id || '')"
              @open-workspace-card="openWorkspaceCard"
            />
          </template>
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
  color: var(--agent-ink);
  background:
    radial-gradient(circle at 18% 12%, rgba(99, 153, 34, 0.06), transparent 32%),
    linear-gradient(180deg, var(--agent-paper) 0%, var(--agent-paper-2) 100%);
  font-family: var(--agent-font-body);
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
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.65rem;
  line-height: 1.15;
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
  color: var(--agent-wrong);
}

.subline {
  margin: 0.45rem 0 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem 1rem;
  font-size: 0.92rem;
  color: var(--agent-ink-3);
}

.header-actions {
  display: flex;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.ghost-btn {
  min-height: 2.55rem;
  padding: 0 0.95rem;
  border: 1px solid var(--agent-line);
  border-radius: 999px;
  background: var(--agent-white);
  color: var(--agent-ink);
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
}

.ghost-btn:disabled {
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

.event-id {
  max-width: 22rem;
  font-size: 0.82rem;
  color: var(--agent-ink-3);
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

.event-id {
  margin: 0;
}

.inline-error {
  margin: 0;
  padding: 0.8rem 0.9rem;
  border-radius: var(--agent-radius-sm);
  background: var(--agent-alert-bg);
  color: var(--agent-alert);
  font-size: 0.88rem;
}

@media (max-width: 720px) {
  .review-header {
    flex-direction: column;
  }

  .panel-head {
    flex-direction: column;
  }

  .message-feed {
    max-height: none;
  }
}
</style>
