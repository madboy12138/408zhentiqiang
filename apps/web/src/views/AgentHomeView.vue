<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AgentHomeTimelineSidebar from '../components/agent/home/AgentHomeTimelineSidebar.vue'
import ConnectionStatusPill from '../components/agent/ConnectionStatusPill.vue'
import CardPart from '../components/agent/parts/CardPart.vue'
import FollowupActionsBar from '../components/agent/parts/FollowupActionsBar.vue'
import MarkdownPart from '../components/agent/parts/MarkdownPart.vue'
import TextPart from '../components/agent/parts/TextPart.vue'
import ToolCallPart from '../components/agent/parts/ToolCallPart.vue'
import { groupMessageParts } from '../components/agent/messageBlocks'
import { useAgentHomePage } from '../composables/agent/useAgentHomePage'
import { useAgentInlinePage } from '../composables/agent/useAgentInlinePage'

const HIDDEN_HOME_CARD_TYPES = new Set([
  'greeting',
  'home_ask_agent_card',
  'onboarding_welcome'
])

const CARD_META = {
  concept_explanation_card: { label: '阅读', tone: 'reading', filter: 'reading' },
  daily_retrospective: { label: '复盘', tone: 'review', filter: 'review' },
  diagnostic_test: { label: '测试', tone: 'test', filter: 'test' },
  greeting: { label: '消息', tone: 'reading', filter: 'reading' },
  onboarding_welcome: { label: '引导', tone: 'plan', filter: 'plan' },
  plan_card: { label: '计划', tone: 'plan', filter: 'plan' },
  practice_question: { label: '测试', tone: 'test', filter: 'test' },
  practice_summary: { label: '测试', tone: 'test', filter: 'test' },
  review_question: { label: '错题', tone: 'wrong', filter: 'wrong' },
  review_summary: { label: '错题', tone: 'wrong', filter: 'wrong' },
  self_assessment: { label: '测试', tone: 'test', filter: 'test' },
  wrong_book_card: { label: '错题', tone: 'wrong', filter: 'wrong' }
}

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

const feedRef = ref(null)
const activeHomeInlineThreadId = ref('')
const composerDraftText = ref('')
const timelineQuery = ref('')
const timelineFilterType = ref('all')
const activeTimelineItemId = ref('')
const flashMessageId = ref('')
let flashTimer = 0

const {
  agentInlineStore,
  cancelErrorText,
  cancelling,
  disconnectAgentStream: disconnectInlineStream,
  reconnectAgentStream: reconnectInlineStream,
  resetInlineLocalState,
  sendErrorText,
  sendInlineText,
  sending: inlineSending,
  stopInlineTurn
} = useAgentInlinePage(activeHomeInlineThreadId)

const inlineMessages = agentInlineStore.messages
const inlineThreadLoading = agentInlineStore.threadLoading
const inlineThreadErrorText = agentInlineStore.threadErrorText
const inlineConnectionStatus = agentInlineStore.connectionStatus
const inlineConnectionDetailRef = agentInlineStore.connectionDetail
const inlineLastEventId = agentInlineStore.lastEventId
const inlineHasInProgressTurn = agentInlineStore.hasInProgressTurn

const showingHomeInline = computed(() => Boolean(activeHomeInlineThreadId.value))

const threadLabel = computed(() => {
  if (!thread.value?.id) return '未创建'
  return `${thread.value.kind || 'home'} · ${String(thread.value.id).slice(0, 8)}`
})

const accountLabel = computed(() => {
  return isLoggedIn.value ? `${userName.value} · ${userAccount.value}` : '未登录'
})

const canSendHomeQuestion = computed(() => {
  if (showingHomeInline.value) {
    return Boolean(composerDraftText.value.trim()) &&
      !inlineSending.value &&
      !inlineHasInProgressTurn.value &&
      isLoggedIn.value &&
      Boolean(activeHomeInlineThreadId.value)
  }
  return Boolean(composerDraftText.value.trim()) &&
    !homeComposerSending.value &&
    !threadLoading.value &&
    isLoggedIn.value &&
    Boolean(thread.value?.id)
})

const homeChatMessages = computed(() => {
  return messages.value
    .map((message) => {
      const parts = visibleHomeMessageParts(message.parts)
      const cardIds = parts
        .filter((part) => part?.type === 'card' && part?.card_id)
        .map((part) => part.card_id)
      return {
        ...message,
        cardIds,
        parts
      }
    })
    .filter((message) => {
      const hasVisibleParts = Array.isArray(message.parts) && message.parts.length > 0
      const hasVisibleText = Boolean(String(message.text || '').trim())
      return hasVisibleParts || hasVisibleText
    })
})

const chatMessages = computed(() => showingHomeInline.value ? inlineMessages.value : homeChatMessages.value)
const chatThreadErrorText = computed(() => showingHomeInline.value ? inlineThreadErrorText.value : threadErrorText.value)
const chatConnectionStatus = computed(() => showingHomeInline.value ? inlineConnectionStatus.value : connectionStatus.value)
const chatConnectionDetail = computed(() => showingHomeInline.value ? inlineConnectionDetailRef.value : connectionDetailRef.value)
const chatLastEventId = computed(() => showingHomeInline.value ? inlineLastEventId.value : lastEventId.value)
const chatLoading = computed(() => showingHomeInline.value ? inlineThreadLoading.value : threadLoading.value)
const composerPlaceholder = computed(() => showingHomeInline.value ? '继续问 Agent...' : '向 Agent 提问...')
const composerDisabled = computed(() => {
  if (showingHomeInline.value) {
    return inlineSending.value || inlineHasInProgressTurn.value || !isLoggedIn.value
  }
  return homeComposerSending.value || threadLoading.value || !isLoggedIn.value
})
const composerButtonLabel = computed(() => {
  if (showingHomeInline.value) return inlineSending.value ? '发送中' : '发送'
  return homeComposerSending.value ? '发送中' : '发送'
})
const inlineCancellationRequested = computed(() => {
  return inlineMessages.value.some((message) => message.role === 'assistant' && message.status === 'cancelling')
})
const chatModeLabel = computed(() => showingHomeInline.value ? '自由追问' : 'Home thread')
const chatStatusFallback = computed(() => showingHomeInline.value ? '等待追问事件流' : '等待工作台事件流')

const timelineItems = computed(() => {
  const items = []
  messages.value.forEach((message, messageIndex) => {
    const cardParts = visibleHomeMessageParts(message.parts)
      .filter((part) => part?.type === 'card')

    cardParts.forEach((card, cardIndex) => {
      const meta = CARD_META[String(card.card_type || '')] || {
        label: '卡片',
        tone: 'muted',
        filter: 'other'
      }
      const date = resolveCardDate(card, message)
      items.push({
        id: `${message.id}-${card.card_id || cardIndex}`,
        cardId: String(card.card_id || ''),
        filter: meta.filter,
        groupLabel: formatGroupLabel(date),
        messageId: String(message.id || ''),
        searchText: normalizeSearchText([
          card.card_type,
          card.state,
          cardTitle(card),
          cardSubtitle(card, message),
          message.text
        ].join(' ')),
        sortIndex: messageIndex * 100 + cardIndex,
        subtitle: cardSubtitle(card, message),
        timeLabel: formatTimeLabel(date, messageIndex, cardIndex),
        title: cardTitle(card),
        tone: meta.tone,
        typeLabel: meta.label
      })
    })
  })

  return items.sort((a, b) => b.sortIndex - a.sortIndex)
})

const visibleTimelineItems = computed(() => {
  const query = normalizeSearchText(timelineQuery.value)
  return timelineItems.value.filter((item) => {
    const matchFilter = timelineFilterType.value === 'all' || item.filter === timelineFilterType.value
    const matchQuery = !query || item.searchText.includes(query)
    return matchFilter && matchQuery
  })
})

const timelineGroups = computed(() => {
  const groups = []
  visibleTimelineItems.value.forEach((item) => {
    const lastGroup = groups[groups.length - 1]
    if (!lastGroup || lastGroup.label !== item.groupLabel) {
      groups.push({
        label: item.groupLabel,
        items: [item]
      })
      return
    }
    lastGroup.items.push(item)
  })
  return groups
})

function normalizeSearchText(value) {
  return String(value || '').trim().toLowerCase()
}

function firstText(...values) {
  for (const value of values) {
    const text = String(value || '').trim()
    if (text) return text
  }
  return ''
}

function shouldHideHomePart(part) {
  return part?.type === 'card' && HIDDEN_HOME_CARD_TYPES.has(String(part.card_type || ''))
}

function visibleHomeMessageParts(parts) {
  return (Array.isArray(parts) ? parts : []).filter((part) => !shouldHideHomePart(part))
}

function cardTitle(card) {
  const payload = card?.payload || {}
  const explicitTitle = firstText(payload.title, payload.plan_task_title, payload.topic, payload.local_date)
  if (explicitTitle) return truncateText(explicitTitle, 28)

  const fallback = {
    concept_explanation_card: '概念解释',
    daily_retrospective: '今日复盘',
    diagnostic_test: '8 题基础诊断',
    greeting: '今日问候',
    onboarding_welcome: '开始学习助手',
    plan_card: '学习计划',
    practice_question: '练习题',
    practice_summary: '练习总结',
    review_question: '错题复习',
    review_summary: '复习总结',
    self_assessment: '基础自评',
    wrong_book_card: '错题提醒'
  }
  return fallback[String(card?.card_type || '')] || '学习卡片'
}

function cardSubtitle(card, message) {
  const payload = card?.payload || {}
  const taskCount = Array.isArray(payload.tasks) ? `${payload.tasks.length} 项任务` : ''
  const questionProgress = payload.total_questions
    ? `${payload.sequence_number || 1}/${payload.total_questions}`
    : ''
  const summary = firstText(
    payload.hint,
    payload.rationale,
    payload.section,
    payload.next_suggestion,
    taskCount,
    questionProgress,
    message?.text
  )
  return truncateText(summary || String(card?.state || 'active'), 36)
}

function truncateText(value, maxLength) {
  const text = String(value || '').trim()
  if (text.length <= maxLength) return text
  return `${text.slice(0, maxLength)}...`
}

function resolveCardDate(card, message) {
  const payload = card?.payload || {}
  const rawDate = firstText(
    payload.submitted_at,
    payload.completed_at,
    payload.created_at,
    payload.local_date,
    message?.finishedAt
  )
  if (!rawDate) return null
  const date = new Date(rawDate)
  return Number.isNaN(date.getTime()) ? null : date
}

function formatGroupLabel(date) {
  if (!date) return '当前会话'
  const today = new Date()
  const startOfToday = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  const startOfDate = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const diffDays = Math.round((startOfToday - startOfDate) / 86400000)
  if (diffDays === 0) return '今天'
  if (diffDays === 1) return '昨天'
  return `${String(date.getMonth() + 1).padStart(2, '0')}/${String(date.getDate()).padStart(2, '0')}`
}

function formatTimeLabel(date, messageIndex, cardIndex) {
  if (!date) return `#${String(messageIndex + 1).padStart(2, '0')}-${cardIndex + 1}`
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

function messageDomId(messageId) {
  return `agent-home-message-${String(messageId || '').replace(/[^a-zA-Z0-9_-]/g, '-')}`
}

function extractThreadId(result) {
  return String(
    result?.thread_id ||
      result?.result?.thread_id ||
      result?.response_result?.thread_id ||
      result?.id ||
      ''
  ).trim()
}

async function scrollFeedToBottom() {
  await nextTick()
  const el = feedRef.value
  if (!el) return
  el.scrollTop = el.scrollHeight
}

async function selectTimelineItem(item) {
  if (showingHomeInline.value) {
    closeHomeInlinePanel()
    await nextTick()
  }
  activeTimelineItemId.value = item.id
  await nextTick()
  const target = document.getElementById(messageDomId(item.messageId))
  if (!target) return
  target.scrollIntoView({ behavior: 'smooth', block: 'center' })
  flashMessageId.value = item.messageId
  window.clearTimeout(flashTimer)
  flashTimer = window.setTimeout(() => {
    flashMessageId.value = ''
  }, 2000)
}

async function sendHomeQuestion() {
  if (!canSendHomeQuestion.value) return
  const text = composerDraftText.value.trim()
  composerDraftText.value = ''
  try {
    if (showingHomeInline.value) {
      await sendInlineText(text)
    } else {
      const inlineThread = await sendHomeComposerText(text)
      const inlineThreadId = extractThreadId(inlineThread)
      if (inlineThreadId) {
        activeHomeInlineThreadId.value = inlineThreadId
      }
    }
    await scrollFeedToBottom()
  } catch {
    composerDraftText.value = text
  }
}

async function submitHomeCardAction(action) {
  const result = await submitCardAction({
    ...action
  })
  if (action?.actionId === 'ask_agent') {
    const inlineThreadId = extractThreadId(result)
    if (inlineThreadId) {
      activeHomeInlineThreadId.value = inlineThreadId
      await nextTick()
      await scrollFeedToBottom()
    }
  }
  return result
}

function closeHomeInlinePanel() {
  disconnectInlineStream()
  resetInlineLocalState()
  agentInlineStore.resetConversation()
  activeHomeInlineThreadId.value = ''
}

function reconnectActiveStream() {
  if (showingHomeInline.value) {
    reconnectInlineStream()
    return
  }
  reconnectAgentStream()
}

function onComposerKeydown(event) {
  if (event.key !== 'Enter' || event.shiftKey) return
  event.preventDefault()
  void sendHomeQuestion()
}

function messageRoleLabel(role) {
  if (role === 'assistant') return 'Agent'
  if (role === 'user') return '你'
  return '系统'
}

watch(
  () => chatMessages.value.map((message) => {
    const partState = (message.parts || [])
      .map((part) => `${part.type}:${part.card_id || part.tool_call_id || ''}:${part.status || part.state || ''}`)
      .join(',')
    return `${message.id}:${message.text}:${message.status}:${partState}`
  }).join('|'),
  () => void scrollFeedToBottom()
)

onMounted(() => {
  if (!isLoggedIn.value) {
    openLoginDialog()
  }
})

onBeforeUnmount(() => {
  window.clearTimeout(flashTimer)
  disconnectAgentStream()
  disconnectInlineStream()
})
</script>

<template>
  <div class="agent-page">
    <main class="agent-workspace">
      <AgentHomeTimelineSidebar
        v-model:filter-type="timelineFilterType"
        v-model:query="timelineQuery"
        :active-item-id="activeTimelineItemId"
        :groups="timelineGroups"
        :is-logged-in="isLoggedIn"
        :loading="threadLoading"
        :user-label="accountLabel"
        @login="openLoginDialog"
        @reconnect="reconnectAgentStream"
        @select="selectTimelineItem"
      />

      <section class="agent-chat-shell" aria-label="Agent 工作台">
        <header class="chat-header">
          <div class="chat-title">
            <p class="eyebrow">Agent</p>
            <h1>Agent 工作台</h1>
            <p class="subline">
              <span>{{ chatModeLabel }}</span>
              <span>{{ accountLabel }}</span>
              <span>{{ showingHomeInline ? `inline · ${activeHomeInlineThreadId.slice(0, 8)}` : threadLabel }}</span>
              <span>事件 {{ chatLastEventId || '--' }}</span>
            </p>
          </div>

          <div class="chat-actions">
            <ConnectionStatusPill
              :status="chatConnectionStatus"
              :detail="chatConnectionDetail"
              :is-logged-in="isLoggedIn"
              :active-fallback="chatStatusFallback"
            />
            <button
              v-if="showingHomeInline"
              type="button"
              class="ghost-btn"
              @click="closeHomeInlinePanel"
            >
              返回工作台
            </button>
            <button v-if="!isLoggedIn" type="button" class="ghost-btn" @click="openLoginDialog">登录</button>
            <button v-else type="button" class="ghost-btn" :disabled="chatLoading" @click="reconnectActiveStream">
              {{ chatLoading ? '准备中' : '重连' }}
            </button>
          </div>
        </header>

        <div ref="feedRef" class="chat-feed learn-soft-scroll">
          <p v-if="chatThreadErrorText" class="inline-error">{{ chatThreadErrorText }}</p>
          <p v-if="showingHomeInline && sendErrorText" class="inline-error">{{ sendErrorText }}</p>
          <p v-if="showingHomeInline && cancelErrorText" class="inline-error">{{ cancelErrorText }}</p>

          <div v-if="!chatMessages.length" class="empty-state">
            <p class="empty-title">{{ showingHomeInline ? '可以开始追问' : '等待首条消息' }}</p>
            <p class="empty-body">
              {{ showingHomeInline ? '这次对话会结合首页学习状态回答。' : '登录后会自动创建或复用 home thread，并连接事件流。' }}
            </p>
          </div>

          <article
            v-for="message in chatMessages"
            :id="messageDomId(message.id)"
            :key="message.id"
            class="chat-message"
            :class="{ flashing: flashMessageId === message.id }"
            :data-message-id="message.id"
            :data-role="message.role"
          >
            <div class="message-bubble" :data-has-card="message.cardIds?.length > 0">
              <p class="message-author">
                <span>{{ messageRoleLabel(message.role) }}</span>
                <span v-if="message.status !== 'done'">{{ message.status }}</span>
              </p>

              <div class="message-parts">
                <template v-if="message.parts?.length">
                  <template
                    v-for="(block, blockIndex) in groupMessageParts(message.parts)"
                    :key="`block-${blockIndex}`"
                  >
                    <div
                      v-if="block.type === 'cards'"
                      class="message-cards-grid"
                      :data-count="block.items.length"
                    >
                      <div
                        v-for="card in block.items"
                        :key="card.card_id || card.tool_call_id || card.id"
                        class="card-part-frame"
                        :data-card-id="card.card_id"
                      >
                        <CardPart
                          :part="card"
                          :submit-action="submitHomeCardAction"
                          :start-practice-task="startPracticeTask"
                          :start-review-task="startReviewTask"
                        />
                      </div>
                    </div>
                    <template v-else>
                      <MarkdownPart
                        v-if="showingHomeInline && message.role === 'assistant' && block.part.type === 'text'"
                        :text="block.part.text"
                      />
                      <TextPart v-else-if="block.part.type === 'text'" :part="block.part" />
                      <ToolCallPart v-else-if="block.part.type === 'tool_call'" :part="block.part" />
                      <FollowupActionsBar
                        v-else-if="block.part.type === 'followup_actions'"
                        :actions="block.part.actions"
                        :message-text="message.text"
                        @close="closeHomeInlinePanel"
                      />
                      <p v-else-if="block.part.type === 'error'" class="inline-error">
                        {{ block.part.message }}
                      </p>
                    </template>
                  </template>
                </template>
                <TextPart v-else-if="message.role !== 'system'" :part="{ type: 'text', text: message.text || '...' }" />
              </div>
              <span v-if="showingHomeInline && message.role === 'assistant' && message.status === 'streaming'" class="typing-dot">回复中...</span>
              <span v-else-if="showingHomeInline && message.role === 'assistant' && message.status === 'cancelling'" class="typing-dot">正在停止...</span>
              <span v-else-if="showingHomeInline && message.role === 'assistant' && message.status === 'cancelled'" class="cancelled-tag">已停止</span>
            </div>
          </article>
        </div>

        <form class="home-composer" @submit.prevent="sendHomeQuestion">
          <p v-if="homeComposerErrorText" class="composer-error">{{ homeComposerErrorText }}</p>
          <div class="composer-bar">
            <textarea
              v-model="composerDraftText"
              rows="1"
              aria-label="向 Agent 提问"
              :placeholder="composerPlaceholder"
              :disabled="composerDisabled"
              @keydown="onComposerKeydown"
            ></textarea>
            <button
              v-if="showingHomeInline && inlineHasInProgressTurn"
              type="button"
              class="stop-btn"
              :disabled="cancelling || inlineCancellationRequested"
              @click="stopInlineTurn"
            >
              {{ cancelling || inlineCancellationRequested ? '停止中' : '停止回复' }}
            </button>
            <button v-else type="submit" class="primary-btn" :disabled="!canSendHomeQuestion">
              {{ composerButtonLabel }}
            </button>
          </div>
        </form>
      </section>
    </main>
  </div>
</template>

<style scoped>
.agent-page {
  min-height: 100vh;
  min-height: 100dvh;
  padding: 1.4rem;
  color: #111827;
  background:
    linear-gradient(180deg, #f7f4ec 0%, #f2efe8 100%);
}

.agent-workspace {
  width: min(1120px, 100%);
  height: calc(100vh - 2.8rem);
  height: calc(100dvh - 2.8rem);
  min-height: 38rem;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 0.9rem;
}

.agent-chat-shell {
  min-width: 0;
  min-height: 0;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  border: 1px solid #e5e0d8;
  border-radius: 8px;
  background: #fffdf8;
  overflow: hidden;
}

.chat-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  padding: 1rem 1.15rem;
  border-bottom: 1px solid #ebe5dc;
  background: #fffdf8;
}

.chat-title {
  min-width: 0;
}

.eyebrow {
  margin: 0;
  color: #6b7280;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0;
  text-transform: uppercase;
}

.chat-title h1 {
  margin: 0.15rem 0 0;
  color: #111827;
  font-size: 1.08rem;
  line-height: 1.25;
  letter-spacing: 0;
}

.subline {
  margin: 0.38rem 0 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 0.7rem;
  color: #6b7280;
  font-size: 0.82rem;
}

.chat-actions {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
}

.ghost-btn,
.primary-btn,
.stop-btn {
  min-height: 2.35rem;
  padding: 0 0.9rem;
  border-radius: 8px;
  font-size: 0.86rem;
  font-weight: 800;
  cursor: pointer;
}

.ghost-btn {
  border: 1px solid #d8d1c7;
  background: #ffffff;
  color: #111827;
}

.primary-btn {
  border: 1px solid #111827;
  background: #111827;
  color: #ffffff;
}

.stop-btn {
  border: 1px solid #d97706;
  background: #fff7ed;
  color: #9a3412;
}

.ghost-btn:hover:not(:disabled),
.primary-btn:hover:not(:disabled),
.stop-btn:hover:not(:disabled) {
  transform: translateY(-1px);
}

.ghost-btn:disabled,
.primary-btn:disabled,
.stop-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

.chat-feed {
  min-height: 0;
  overflow: auto;
  display: grid;
  align-content: start;
  gap: 0.78rem;
  padding: 1rem 1.15rem;
  background: #fbf8f2;
}

.empty-state {
  display: grid;
  gap: 0.25rem;
  align-content: center;
  min-height: 16rem;
  border: 1px dashed #d9d2c8;
  border-radius: 8px;
  background: #fffdf8;
  color: #6b7280;
  text-align: center;
}

.empty-title,
.empty-body,
.inline-error,
.composer-error,
.message-author {
  margin: 0;
}

.empty-title {
  color: #111827;
  font-size: 0.96rem;
  font-weight: 800;
}

.empty-body {
  font-size: 0.88rem;
}

.chat-message {
  display: flex;
  transition: background-color 0.2s ease, box-shadow 0.2s ease;
}

.chat-message[data-role='user'] {
  justify-content: flex-end;
}

.chat-message[data-role='assistant'],
.chat-message[data-role='system'] {
  justify-content: flex-start;
}

.chat-message.flashing {
  border-radius: 8px;
  animation: home-highlight 2s ease;
}

@keyframes home-highlight {
  0% {
    box-shadow: 0 0 0 0 rgba(217, 119, 6, 0.22);
    background: rgba(255, 247, 237, 0.9);
  }

  55% {
    box-shadow: 0 0 0 5px rgba(217, 119, 6, 0.1);
    background: rgba(255, 251, 235, 0.7);
  }

  100% {
    box-shadow: none;
    background: transparent;
  }
}

.message-bubble {
  width: min(690px, 92%);
  display: grid;
  gap: 0.55rem;
  padding: 0.78rem 0.85rem;
  border: 1px solid #ebe5dc;
  border-radius: 8px;
  background: #ffffff;
}

.chat-message[data-role='user'] .message-bubble {
  width: min(560px, 84%);
  border-color: #bfdbfe;
  background: #eff6ff;
}

.message-bubble[data-has-card='true'] {
  width: min(720px, 96%);
  padding: 0;
  border: 0;
  background: transparent;
}

.message-bubble[data-has-card='true'] .message-author {
  padding: 0 0.1rem;
}

.message-author {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  color: #6b7280;
  font-size: 0.72rem;
  font-weight: 800;
  text-transform: uppercase;
}

.message-parts {
  display: grid;
  gap: 0.72rem;
}

.typing-dot,
.cancelled-tag {
  width: fit-content;
  padding: 0.22rem 0.46rem;
  border-radius: 8px;
  font-size: 0.74rem;
  font-weight: 800;
}

.typing-dot {
  background: #eef2ff;
  color: #3730a3;
}

.cancelled-tag {
  background: #f3f4f6;
  color: #4b5563;
}

.message-cards-grid {
  display: grid;
  gap: 0.6rem;
  min-width: 0;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
}

.message-cards-grid[data-count='1'] {
  grid-template-columns: minmax(0, min(60%, 320px));
}

.card-part-frame {
  min-width: 0;
}

.card-part-frame :deep(.primary-btn) {
  border-color: #111827;
  background: #111827;
  color: #ffffff;
}

.card-part-frame :deep(.secondary-btn) {
  border-color: #d8d1c7;
  background: #ffffff;
  color: #111827;
}

.card-part-frame :deep(.home-ask-agent-card),
.card-part-frame :deep(.plan-card),
.card-part-frame :deep(.diagnostic-card),
.card-part-frame :deep(.assessment-card),
.card-part-frame :deep(.daily-retrospective-card),
.card-part-frame :deep(.wrong-book-card),
.card-part-frame :deep(.concept-explanation-card) {
  border-color: #d8d1c7;
  box-shadow: none;
}

.inline-error,
.composer-error {
  padding: 0.72rem 0.78rem;
  border-radius: 8px;
  background: #fef2f2;
  color: #991b1b;
  font-size: 0.86rem;
}

.home-composer {
  display: grid;
  gap: 0.55rem;
  padding: 0.78rem 1.15rem;
  border-top: 1px solid #ebe5dc;
  background: #fffdf8;
}

.composer-bar {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 0.62rem;
}

.home-composer textarea {
  width: 100%;
  max-height: 8rem;
  min-height: 2.55rem;
  resize: vertical;
  padding: 0.7rem 0.78rem;
  border: 1px solid #d8d1c7;
  border-radius: 8px;
  background: #ffffff;
  color: #111827;
  font: inherit;
  font-size: 0.94rem;
  line-height: 1.45;
}

.home-composer textarea:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
}

.home-composer textarea:disabled {
  opacity: 0.62;
}

@media (max-width: 960px) {
  .agent-page {
    padding: 0.85rem;
  }

  .agent-workspace {
    height: auto;
    min-height: 0;
    grid-template-columns: 1fr;
  }

  .agent-chat-shell {
    min-height: 42rem;
  }

  .chat-header,
  .chat-actions {
    flex-direction: column;
  }

  .chat-actions {
    align-items: stretch;
  }
}

@media (max-width: 640px) {
  .agent-page {
    padding: 0;
  }

  .agent-workspace {
    width: 100%;
    gap: 0;
  }

  .agent-chat-shell,
  :deep(.agent-timeline-sidebar) {
    border-right: 0;
    border-left: 0;
    border-radius: 0;
  }

  .chat-feed,
  .chat-header,
  .home-composer {
    padding-right: 0.85rem;
    padding-left: 0.85rem;
  }

  .message-bubble,
  .message-bubble[data-has-card='true'],
  .chat-message[data-role='user'] .message-bubble {
    width: 100%;
  }

  .composer-bar {
    grid-template-columns: 1fr;
  }

  .primary-btn,
  .stop-btn {
    width: 100%;
  }
}
</style>
