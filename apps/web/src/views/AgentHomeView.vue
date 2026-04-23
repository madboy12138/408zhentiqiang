<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AgentHomeTimelineSidebar from '../components/agent/home/AgentHomeTimelineSidebar.vue'
import ConnectionStatusPill from '../components/agent/ConnectionStatusPill.vue'
import CardPart from '../components/agent/parts/CardPart.vue'
import ChipsPart from '../components/agent/parts/ChipsPart.vue'
import FollowupActionsBar from '../components/agent/parts/FollowupActionsBar.vue'
import MarkdownPart from '../components/agent/parts/MarkdownPart.vue'
import TextPart from '../components/agent/parts/TextPart.vue'
import ToolCallPart from '../components/agent/parts/ToolCallPart.vue'
import { groupMessageParts } from '../components/agent/messageBlocks'
import { useAgentHomePage } from '../composables/agent/useAgentHomePage'
import { useCurrentExamIdentity } from '../composables/useCurrentExamIdentity'

const HIDDEN_HOME_CARD_TYPES = new Set([
  'greeting',
  'home_ask_agent_card',
  'onboarding_welcome'
])

const CARD_META = {
  concept_explanation_card: { label: '网课', tone: 'reading', filter: 'reading' },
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

const COMPLETED_CARD_STATES = new Set(['completed', 'archived', 'cancelled', 'expired'])

const route = useRoute()
const router = useRouter()

const {
  agentHomeStore,
  disconnectAgentStream,
  homeCancelErrorText,
  homeCancelling,
  homeComposerErrorText,
  homeComposerSending,
  isLoggedIn,
  logout,
  openAvatarDialog,
  openLoginDialog,
  reconnectAgentStream,
  sendHomeComposerText,
  startPracticeTask,
  startReviewTask,
  stopHomeTurn,
  submitCardAction,
  userAccount,
  userAvatar,
  userName
} = useAgentHomePage()

const { currentExamTitle } = useCurrentExamIdentity(route)

const threadLoading = agentHomeStore.threadLoading
const threadErrorText = agentHomeStore.threadErrorText
const thread = agentHomeStore.thread
const messages = agentHomeStore.messages
const connectionStatus = agentHomeStore.connectionStatus
const connectionDetailRef = agentHomeStore.connectionDetail
const hasInProgressTurn = agentHomeStore.hasInProgressTurn

const feedRef = ref(null)
const composerDraftText = ref('')
const timelineQuery = ref('')
const timelineFilterType = ref('all')
const activeTimelineItemId = ref('')
const flashMessageId = ref('')
let flashTimer = 0

const identityLabel = computed(() => {
  const exam = String(currentExamTitle.value || '').trim()
  return exam ? `${exam} · 当前` : '考研 · 当前'
})

const canSendHomeQuestion = computed(() => {
  return Boolean(composerDraftText.value.trim()) &&
    !homeComposerSending.value &&
    !hasInProgressTurn.value &&
    !threadLoading.value &&
    isLoggedIn.value &&
    Boolean(thread.value?.id)
})

const chatMessages = computed(() => {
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

const chatThreadErrorText = computed(() => threadErrorText.value)
const chatConnectionStatus = computed(() => connectionStatus.value)
const chatConnectionDetail = computed(() => connectionDetailRef.value)
const chatLoading = computed(() => threadLoading.value)
const composerPlaceholder = '问点什么，或拖拽一张卡片进来继续深入...'
const composerDisabled = computed(() => {
  return homeComposerSending.value || hasInProgressTurn.value || threadLoading.value || !isLoggedIn.value
})
const composerButtonLabel = computed(() => homeComposerSending.value ? '发送中' : '发送')
const homeCancellationRequested = computed(() => {
  return messages.value.some((message) => message.role === 'assistant' && message.status === 'cancelling')
})
const chatStatusFallback = '等待工作台事件流'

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
      const state = String(card?.state || '').toLowerCase()
      const isPinnedFirstPlan =
        String(card.card_type || '') === 'plan_card' && card?.meta?.is_first_plan === true
      items.push({
        id: `${message.id}-${card.card_id || cardIndex}`,
        cardId: String(card.card_id || ''),
        cardType: String(card.card_type || ''),
        cardState: state,
        completed: COMPLETED_CARD_STATES.has(state),
        filter: meta.filter,
        groupLabel: isPinnedFirstPlan ? '建档' : formatGroupLabel(date),
        isPinned: isPinnedFirstPlan,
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

const activeCardCount = computed(() => {
  return timelineItems.value.reduce((sum, item) => sum + (item.completed ? 0 : 1), 0)
})

const todayProgressPercent = computed(() => {
  const todayItems = timelineItems.value.filter((item) => String(item.groupLabel || '').startsWith('今天'))
  if (!todayItems.length) return 0
  const completed = todayItems.reduce((sum, item) => sum + (item.completed ? 1 : 0), 0)
  return Math.round((completed / todayItems.length) * 100)
})

const workspaceTitle = computed(() => {
  const planItem = timelineItems.value.find((item) => item.cardType === 'plan_card')
  if (planItem?.title) return planItem.title
  if (thread.value?.title) return String(thread.value.title)
  return '学习助手工作台'
})

const workspaceSubtitle = computed(() => {
  const totalCards = timelineItems.value.length
  if (!totalCards) return '等待首条卡片'
  const active = activeCardCount.value
  return `${active} 个活跃卡片 · 今日进度 ${todayProgressPercent.value}%`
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
  const pinnedItems = []
  const regularItems = []
  visibleTimelineItems.value.forEach((item) => {
    if (item.isPinned) pinnedItems.push(item)
    else regularItems.push(item)
  })

  const groups = []
  if (pinnedItems.length) {
    groups.push({
      label: pinnedItems[0].groupLabel || '建档',
      items: pinnedItems,
      pinned: true
    })
  }

  regularItems.forEach((item) => {
    const lastGroup = groups[groups.length - 1]
    if (!lastGroup || lastGroup.pinned || lastGroup.label !== item.groupLabel) {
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
  const monthDay = `${String(date.getMonth() + 1).padStart(2, '0')}/${String(date.getDate()).padStart(2, '0')}`
  if (diffDays === 0) return `今天 · ${monthDay}`
  if (diffDays === 1) return `昨天 · ${monthDay}`
  return monthDay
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
    await sendHomeComposerText(text)
    await scrollFeedToBottom()
  } catch {
    composerDraftText.value = text
  }
}

async function onChipSelect(chip) {
  const text = String(chip?.value || chip?.label || '').trim()
  if (!text || homeComposerSending.value || !isLoggedIn.value) return
  try {
    await sendHomeComposerText(text)
    await scrollFeedToBottom()
  } catch {
    // 失败信息已由 composer 自带错误处理呈现，此处忽略以免阻断 UI。
  }
}

async function submitHomeCardAction(action) {
  const result = await submitCardAction({
    ...action
  })
  if (action?.actionId === 'ask_agent') {
    const inlineThreadId = extractThreadId(result)
    if (inlineThreadId) {
      await router.push({
        name: 'agent-inline',
        params: { threadId: inlineThreadId }
      })
    }
  }
  return result
}

function reconnectActiveStream() {
  reconnectAgentStream()
}

function startNewConversation() {
  reconnectAgentStream()
}

function onComposerKeydown(event) {
  if (event.key !== 'Enter' || event.shiftKey) return
  event.preventDefault()
  void sendHomeQuestion()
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

onBeforeUnmount(() => {
  window.clearTimeout(flashTimer)
  disconnectAgentStream()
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
        :user-name="userName"
        :user-account="userAccount"
        :user-avatar="userAvatar"
        :user-identity-label="identityLabel"
        @reconnect="reconnectAgentStream"
        @new-conversation="startNewConversation"
        @select="selectTimelineItem"
        @login="openLoginDialog"
        @add-account="openLoginDialog"
        @open-settings="openAvatarDialog"
        @logout="logout"
      />

      <section class="agent-chat-shell" aria-label="Agent 工作台">
        <header class="chat-header">
          <div class="chat-title">
            <h1>{{ workspaceTitle }}</h1>
            <p class="subline">
              <span>{{ workspaceSubtitle }}</span>
              <span class="dot-sep" aria-hidden="true">·</span>
              <ConnectionStatusPill
                class="header-pill"
                :status="chatConnectionStatus"
                :detail="chatConnectionDetail"
                :is-logged-in="isLoggedIn"
                :active-fallback="chatStatusFallback"
              />
            </p>
          </div>

          <div class="chat-actions">
            <button
              type="button"
              class="pill-btn"
              :disabled="chatLoading || !isLoggedIn"
              @click="reconnectActiveStream"
            >
              {{ chatLoading ? '准备中' : '重连' }}
            </button>
            <button type="button" class="icon-btn" aria-label="导出">
              <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
                <path d="M8 2.5 V10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
                <path d="M5 6.5 L8 10 L11 6.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                <path d="M3.5 12 V13.2 H12.5 V12" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
              <span>导出</span>
            </button>
            <button type="button" class="icon-btn icon-only" aria-label="更多操作">
              <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
                <circle cx="3.4" cy="8" r="1.3" fill="currentColor" />
                <circle cx="8" cy="8" r="1.3" fill="currentColor" />
                <circle cx="12.6" cy="8" r="1.3" fill="currentColor" />
              </svg>
            </button>
          </div>
        </header>

        <div ref="feedRef" class="chat-feed learn-soft-scroll">
          <p v-if="chatThreadErrorText" class="inline-error">{{ chatThreadErrorText }}</p>
          <p v-if="homeCancelErrorText" class="inline-error">{{ homeCancelErrorText }}</p>

          <div v-if="!chatMessages.length" class="empty-state">
            <p class="empty-title">等待首条消息</p>
            <p class="empty-body">
              登录后会自动创建或复用 home thread，并连接事件流。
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
                        v-if="message.role === 'assistant' && block.part.type === 'text'"
                        :text="block.part.text"
                      />
                      <TextPart v-else-if="block.part.type === 'text'" :part="block.part" />
                      <ChipsPart
                        v-else-if="block.part.type === 'chips'"
                        :part="block.part"
                        :disabled="homeComposerSending || !isLoggedIn"
                        @select="onChipSelect"
                      />
                      <ToolCallPart v-else-if="block.part.type === 'tool_call'" :part="block.part" />
                      <FollowupActionsBar
                        v-else-if="block.part.type === 'followup_actions'"
                        :actions="block.part.actions"
                        :message-text="message.text"
                      />
                      <p v-else-if="block.part.type === 'error'" class="inline-error">
                        {{ block.part.message }}
                      </p>
                    </template>
                  </template>
                </template>
                <TextPart v-else-if="message.role !== 'system'" :part="{ type: 'text', text: message.text || '...' }" />
              </div>
              <span v-if="message.role === 'assistant' && message.status === 'streaming'" class="typing-dot">回复中...</span>
              <span v-else-if="message.role === 'assistant' && message.status === 'cancelling'" class="typing-dot">正在停止...</span>
              <span v-else-if="message.role === 'assistant' && message.status === 'cancelled'" class="cancelled-tag">已停止</span>
            </div>
          </article>
        </div>

        <form class="home-composer" @submit.prevent="sendHomeQuestion">
          <p v-if="homeComposerErrorText" class="composer-error">{{ homeComposerErrorText }}</p>
          <div class="composer-bar">
            <button type="button" class="composer-icon" tabindex="-1" aria-label="附加卡片">
              <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
                <path d="M10.5 4.2 L5.6 9.1 a1.9 1.9 0 1 0 2.7 2.7 L13 7" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </button>
            <textarea
              v-model="composerDraftText"
              rows="1"
              aria-label="向 Agent 提问"
              :placeholder="composerPlaceholder"
              :disabled="composerDisabled"
              @keydown="onComposerKeydown"
            ></textarea>
            <button type="button" class="composer-icon" tabindex="-1" aria-label="语音输入">
              <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
                <rect x="6.2" y="2.5" width="3.6" height="7" rx="1.8" fill="none" stroke="currentColor" stroke-width="1.4" />
                <path d="M3.5 8.5 a4.5 4.5 0 0 0 9 0" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                <line x1="8" y1="13" x2="8" y2="14.5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
              </svg>
            </button>
            <button
              v-if="hasInProgressTurn"
              type="button"
              class="send-btn stop-state"
              :disabled="homeCancelling || homeCancellationRequested"
              :aria-label="homeCancelling || homeCancellationRequested ? '停止中' : '停止回复'"
              @click="stopHomeTurn"
            >
              <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
                <rect x="4.5" y="4.5" width="7" height="7" rx="1" fill="currentColor" />
              </svg>
            </button>
            <button
              v-else
              type="submit"
              class="send-btn"
              :disabled="!canSendHomeQuestion"
              :aria-label="composerButtonLabel"
            >
              <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
                <path d="M8 13 V3.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
                <path d="M4.4 6.8 L8 3.2 L11.6 6.8" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </button>
          </div>
          <p class="composer-hint">卡片会在对话中生成并自动归档到左侧时间线</p>
        </form>
      </section>
    </main>
  </div>
</template>

<style scoped>
.agent-page {
  min-height: 100vh;
  min-height: 100dvh;
  color: #111827;
  background: #f3efe2;
}

.agent-workspace {
  width: min(1180px, 100%);
  min-height: 38rem;
  margin: 0 auto;
  padding: 1.4rem;
  display: grid;
  grid-template-columns: 268px minmax(0, 1fr);
  gap: 0.95rem;
}

.agent-chat-shell {
  min-width: 0;
  min-height: 0;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  border: 1px solid #ece6da;
  border-radius: 14px;
  background: #ffffff;
  overflow: hidden;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.95rem 1.2rem;
  border-bottom: 1px solid #ece6da;
  background: #ffffff;
}

.chat-title {
  min-width: 0;
}

.chat-title h1 {
  margin: 0;
  color: #111827;
  font-size: 1.05rem;
  font-weight: 800;
  line-height: 1.25;
  letter-spacing: 0;
}

.subline {
  margin: 0.32rem 0 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem 0.6rem;
  color: #6b7280;
  font-size: 0.78rem;
}

.dot-sep {
  color: #cbd5e1;
}

.header-pill {
  font-size: 0.74rem;
}

.chat-actions {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}

.pill-btn,
.icon-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  min-height: 2rem;
  padding: 0 0.85rem;
  border-radius: 999px;
  border: 1px solid #ece6da;
  background: #f9f6ee;
  color: #111827;
  font-size: 0.78rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
}

.pill-btn:hover:not(:disabled),
.icon-btn:hover:not(:disabled) {
  background: #f1ecdf;
  transform: translateY(-1px);
}

.pill-btn:disabled,
.icon-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.icon-btn.icon-only {
  padding: 0;
  width: 2rem;
  justify-content: center;
}

.chat-feed {
  min-height: 0;
  overflow: auto;
  display: grid;
  align-content: start;
  gap: 1.4rem;
  padding: 1.1rem 1.4rem 1.2rem;
  background: #ffffff;
}

.empty-state {
  display: grid;
  gap: 0.25rem;
  align-content: center;
  min-height: 16rem;
  border: 1px dashed #e3dccd;
  border-radius: 12px;
  background: #fbf8f1;
  color: #6b7280;
  text-align: center;
}

.empty-title,
.empty-body,
.inline-error,
.composer-error,
.composer-hint {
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
  border-radius: 12px;
  animation: home-highlight 2s ease;
}

@keyframes home-highlight {
  0% {
    box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.22);
    background: rgba(234, 242, 254, 0.9);
  }

  55% {
    box-shadow: 0 0 0 5px rgba(37, 99, 235, 0.08);
    background: rgba(234, 242, 254, 0.55);
  }

  100% {
    box-shadow: none;
    background: transparent;
  }
}

.message-bubble {
  width: min(720px, 94%);
  display: grid;
  gap: 0.6rem;
  color: #1f2937;
  font-size: 0.94rem;
  line-height: 1.55;
}

.chat-message[data-role='assistant'] .message-bubble,
.chat-message[data-role='system'] .message-bubble {
  max-width: min(720px, 90%);
}

.chat-message[data-role='assistant'] .message-bubble,
.chat-message[data-role='system'] .message-bubble,
.chat-message[data-role='assistant'] .message-bubble[data-has-card='true'],
.chat-message[data-role='system'] .message-bubble[data-has-card='true'] {
  padding: 0;
  background: transparent;
  border: 0;
  box-shadow: none;
}

.chat-message[data-role='user'] .message-bubble {
  width: fit-content;
  max-width: min(520px, 78%);
  margin-left: auto;
  padding: 0.65rem 1rem;
  border-radius: 18px;
  background: #f1f3f5;
  color: #111827;
  font-size: 0.92rem;
}

.message-bubble[data-has-card='true'] {
  width: min(760px, 98%);
}

.message-parts {
  display: grid;
  gap: 0.72rem;
}

.typing-dot,
.cancelled-tag {
  width: fit-content;
  padding: 0.22rem 0.55rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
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
  display: flex;
  flex-wrap: wrap;
  gap: 0.7rem;
  min-width: 0;
}

.card-part-frame {
  flex: 0 1 240px;
  min-width: 200px;
  max-width: 280px;
}

.card-part-frame :deep(.primary-btn) {
  border-color: #111827;
  background: #111827;
  color: #ffffff;
}

.card-part-frame :deep(.secondary-btn) {
  border-color: #ece6da;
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
  border-color: #ece6da;
  box-shadow: none;
  border-radius: 12px;
}

.inline-error,
.composer-error {
  padding: 0.7rem 0.85rem;
  border-radius: 10px;
  background: #fef2f2;
  color: #991b1b;
  font-size: 0.86rem;
}

.home-composer {
  display: grid;
  gap: 0.45rem;
  padding: 0.85rem 1.2rem 1rem;
  border-top: 1px solid #ece6da;
  background: #ffffff;
}

.composer-bar {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 0.4rem;
  padding: 0.45rem 0.55rem 0.45rem 0.8rem;
  border: 1px solid #ece6da;
  border-radius: 999px;
  background: #faf7ef;
  transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
}

.composer-bar:focus-within {
  border-color: #c7dcfb;
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
}

.composer-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.85rem;
  height: 1.85rem;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: #6b7280;
  cursor: default;
}

.composer-icon:hover {
  color: #111827;
  background: #efeadf;
}

.home-composer textarea {
  width: 100%;
  max-height: 8rem;
  min-height: 1.85rem;
  resize: none;
  padding: 0.32rem 0.2rem;
  border: 0;
  background: transparent;
  color: #111827;
  font: inherit;
  font-size: 0.94rem;
  line-height: 1.45;
}

.home-composer textarea:focus {
  outline: none;
}

.home-composer textarea::placeholder {
  color: #9ca3af;
}

.home-composer textarea:disabled {
  opacity: 0.62;
}

.send-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2.05rem;
  height: 2.05rem;
  border: 0;
  border-radius: 999px;
  background: #111827;
  color: #ffffff;
  cursor: pointer;
  transition: transform 0.15s ease, opacity 0.15s ease;
}

.send-btn:hover:not(:disabled) {
  transform: translateY(-1px);
}

.send-btn:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.send-btn.stop-state {
  background: #d97706;
}

.composer-hint {
  text-align: center;
  color: #94a3b8;
  font-size: 0.74rem;
}

@media (max-width: 960px) {
  .agent-workspace {
    padding: 0.85rem;
    min-height: 0;
    grid-template-columns: 1fr;
  }

  .agent-chat-shell {
    min-height: 42rem;
  }

  .chat-header,
  .chat-actions {
    flex-wrap: wrap;
  }

  .chat-actions {
    justify-content: flex-end;
  }
}

@media (max-width: 640px) {
  .agent-workspace {
    width: 100%;
    padding: 0;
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
  .message-bubble[data-has-card='true'] {
    width: 100%;
  }

  .chat-message[data-role='user'] .message-bubble {
    width: fit-content;
    max-width: min(100%, 520px);
  }

  .composer-bar {
    grid-template-columns: auto minmax(0, 1fr) auto;
  }

  .composer-bar .composer-icon:nth-of-type(2) {
    display: none;
  }
}
</style>
