<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AgentHomeTimelineSidebar from '../components/agent/home/AgentHomeTimelineSidebar.vue'
import CardWorkspacePanel from '../components/agent/cards/_shared/CardWorkspacePanel.vue'
import ConnectionStatusPill from '../components/agent/ConnectionStatusPill.vue'
import MessageItem from '../components/agent/MessageItem.vue'
import ExamCountdownBadge from '../components/countdown/ExamCountdownBadge.vue'
import { getCardSummary } from '../components/agent/cards/_shared/cardSummary'
import { resolveCardRenderer } from '../components/agent/cards/registry'
import { useAgentHomePage } from '../composables/agent/useAgentHomePage'
import { useCurrentExamIdentity } from '../composables/useCurrentExamIdentity'

const CARD_META = {
  concept_explanation_card: { label: '网课', tone: 'reading', filter: 'reading' },
  daily_retrospective: { label: '复盘', tone: 'review', filter: 'review' },
  diagnostic_test: { label: '测试', tone: 'test', filter: 'test' },
  plan_adjustment_card: { label: '建议', tone: 'plan', filter: 'plan' },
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

const { currentExamCode, currentExamTitle } = useCurrentExamIdentity(route)

const threadLoading = agentHomeStore.threadLoading
const threadErrorText = agentHomeStore.threadErrorText
const thread = agentHomeStore.thread
const messages = agentHomeStore.messages
const connectionStatus = agentHomeStore.connectionStatus
const connectionDetailRef = agentHomeStore.connectionDetail
const hasInProgressTurn = agentHomeStore.hasInProgressTurn

const feedRef = ref(null)
const composerInputRef = ref(null)
const composerDraftText = ref('')
const timelineQuery = ref('')
const timelineFilterType = ref('all')
const activeTimelineItemId = ref('')
const flashMessageId = ref('')
const activeWorkspaceCardId = ref('')
const activeWorkspaceMessageId = ref('')
const pendingWorkspaceCard = ref(null)
const feedScrollBeforeWorkspace = ref(0)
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
    .map((message) => ({
      ...message,
      parts: visibleHomeMessageParts(message.parts)
    }))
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
const composerPlaceholder = computed(() => {
  const title = activeWorkspaceSummary.value?.title
  return activeWorkspaceCard.value
    ? `继续问「${title || '这张卡'}」...`
    : '问点什么，或拖拽一张卡片进来继续深入...'
})
const composerDisabled = computed(() => {
  return homeComposerSending.value || hasInProgressTurn.value || threadLoading.value || !isLoggedIn.value
})
const composerButtonLabel = computed(() => homeComposerSending.value ? '发送中' : '发送')
const homeCancellationRequested = computed(() => {
  return messages.value.some((message) => message.role === 'assistant' && message.status === 'cancelling')
})
const chatStatusFallback = '等待工作台事件流'

const activeWorkspaceRecord = computed(() => {
  const cardId = String(activeWorkspaceCardId.value || '').trim()
  if (!cardId) return null
  for (const message of chatMessages.value) {
    const card = visibleHomeMessageParts(message.parts)
      .find((part) => part?.type === 'card' && String(part.card_id || '') === cardId)
    if (card) {
      return { card, messageId: String(message.id || '') }
    }
  }
  if (pendingWorkspaceCard.value && String(pendingWorkspaceCard.value.card_id || '') === cardId) {
    return { card: pendingWorkspaceCard.value, messageId: String(activeWorkspaceMessageId.value || '') }
  }
  return null
})

const activeWorkspaceCard = computed(() => activeWorkspaceRecord.value?.card || null)
const activeWorkspaceRenderer = computed(() => {
  return activeWorkspaceCard.value ? resolveCardRenderer(activeWorkspaceCard.value) : null
})
const activeWorkspaceSummary = computed(() => {
  return activeWorkspaceCard.value ? getCardSummary(activeWorkspaceCard.value) : null
})
const focusedWorkspaceMessages = computed(() => {
  const cardId = String(activeWorkspaceCard.value?.card_id || '').trim()
  if (!cardId) return []
  const focused = []
  let includeAssistantReply = false
  for (const message of chatMessages.value) {
    const sourceCardId = messageSourceCardId(message)
    if (message.role === 'user') {
      includeAssistantReply = sourceCardId === cardId
      if (includeAssistantReply) focused.push(message)
      continue
    }
    if (sourceCardId === cardId || includeAssistantReply) {
      focused.push(message)
    }
  }
  return focused
})
const workspaceComposerContext = computed(() => {
  const summary = activeWorkspaceSummary.value
  if (!activeWorkspaceCard.value || !summary) return ''
  return `正在围绕「${summary.title || '这张卡'}」追问`
})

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
        focusHint: isPlanAdjustmentFocusHint(card),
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

function visibleHomeMessageParts(parts) {
  return Array.isArray(parts) ? parts : []
}

function isPlanAdjustmentFocusHint(card) {
  return String(card?.card_type || '') === 'plan_adjustment_card' && card?.focus_hint === true
}

function cardTitle(card) {
  const payload = card?.payload || {}
  const explicitTitle = firstText(payload.title, payload.plan_task_title, payload.topic, payload.local_date)
  if (explicitTitle) return truncateText(explicitTitle, 28)

  const fallback = {
    concept_explanation_card: '概念解释',
    daily_retrospective: '今日复盘',
    diagnostic_test: '8 题基础诊断',
    plan_adjustment_card: '待确认计划建议',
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

function sourceCardIdFromContext(context) {
  if (!context || typeof context !== 'object') return ''
  return String(
    context.source_card_id ||
      context.source_card?.card_id ||
      context.card?.card_id ||
      ''
  ).trim()
}

function messageSourceCardId(message) {
  const meta = message?.meta || {}
  return String(
    meta?.client?.source_card_id ||
      sourceCardIdFromContext(meta?.context_snapshot) ||
      meta?.source_card_id ||
      ''
  ).trim()
}

function findCardRecord(cardId) {
  const normalizedCardId = String(cardId || '').trim()
  if (!normalizedCardId) return null
  for (const message of chatMessages.value) {
    const card = visibleHomeMessageParts(message.parts)
      .find((part) => part?.type === 'card' && String(part.card_id || '') === normalizedCardId)
    if (card) return { card, messageId: String(message.id || '') }
  }
  return null
}

function readPendingWorkspaceCard(cardId) {
  if (typeof window === 'undefined') return null
  try {
    const raw = window.sessionStorage.getItem('agent:pending-source-card')
    const card = raw ? JSON.parse(raw) : null
    if (!card || typeof card !== 'object') return null
    if (String(card.card_id || '') !== String(cardId || '')) return null
    return card
  } catch {
    return null
  }
}

function clearPendingWorkspaceCard() {
  pendingWorkspaceCard.value = null
  if (typeof window !== 'undefined') {
    window.sessionStorage.removeItem('agent:pending-source-card')
  }
}

async function focusComposerInput() {
  await nextTick()
  composerInputRef.value?.focus?.()
}

async function openWorkspaceCard(payload) {
  const card = payload?.card || payload
  const cardId = String(card?.card_id || '').trim()
  if (!cardId) return
  const el = feedRef.value
  if (!activeWorkspaceCardId.value && el) {
    feedScrollBeforeWorkspace.value = el.scrollTop
  }
  activeWorkspaceCardId.value = cardId
  activeWorkspaceMessageId.value = String(payload?.messageId || activeWorkspaceMessageId.value || '')
  pendingWorkspaceCard.value = null
  const item = timelineItems.value.find((entry) => entry.cardId === cardId)
  if (item) activeTimelineItemId.value = item.id
  await nextTick()
  if (feedRef.value) {
    feedRef.value.scrollTop = 0
  }
}

async function openWorkspaceCardFromRoute() {
  const cardId = String(route.query.source_card_id || route.query.card_id || '').trim()
  if (!cardId) return
  const record = findCardRecord(cardId)
  if (record) {
    await openWorkspaceCard(record)
    await focusComposerInput()
    return
  }
  const pending = readPendingWorkspaceCard(cardId)
  if (pending) {
    pendingWorkspaceCard.value = pending
    activeWorkspaceCardId.value = cardId
    activeWorkspaceMessageId.value = ''
    await nextTick()
    if (feedRef.value) feedRef.value.scrollTop = 0
    await focusComposerInput()
  }
}

async function closeWorkspaceCard({ restore = true } = {}) {
  const messageId = activeWorkspaceMessageId.value
  activeWorkspaceCardId.value = ''
  activeWorkspaceMessageId.value = ''
  clearPendingWorkspaceCard()
  await nextTick()
  if (!restore) return
  const target = messageId ? document.getElementById(messageDomId(messageId)) : null
  if (target) {
    target.scrollIntoView({ behavior: 'smooth', block: 'center' })
    flashMessageId.value = messageId
    window.clearTimeout(flashTimer)
    flashTimer = window.setTimeout(() => {
      flashMessageId.value = ''
    }, 2000)
    return
  }
  if (feedRef.value) {
    feedRef.value.scrollTop = feedScrollBeforeWorkspace.value
  }
}

async function askActiveWorkspaceCard(card = activeWorkspaceCard.value) {
  const cardId = String(card?.card_id || '').trim()
  if (cardId && cardId !== activeWorkspaceCardId.value) {
    await openWorkspaceCard({ card, messageId: activeWorkspaceMessageId.value })
  }
  await focusComposerInput()
}

async function scrollFeedToBottom() {
  await nextTick()
  const el = feedRef.value
  if (!el) return
  el.scrollTop = el.scrollHeight
}

async function selectTimelineItem(item) {
  activeTimelineItemId.value = item.id
  if (item.cardId) {
    const record = findCardRecord(item.cardId)
    if (record) {
      await openWorkspaceCard(record)
      return
    }
  }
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
  const card = activeWorkspaceCard.value
  composerDraftText.value = ''
  try {
    await sendHomeComposerText(text, card ? {
      sourceCardId: card.card_id,
      sourceCardType: card.card_type
    } : {})
    await scrollFeedToBottom()
  } catch {
    composerDraftText.value = text
  }
}

async function onChipSelect(chip) {
  const text = String(chip?.value || chip?.label || '').trim()
  if (!text || homeComposerSending.value || !isLoggedIn.value) return
  const card = activeWorkspaceCard.value
  try {
    await sendHomeComposerText(text, {
      sourceChipId: chip?.id || '',
      sourceChipSetId: chip?.chip_set_id || '',
      ...(card ? { sourceCardId: card.card_id, sourceCardType: card.card_type } : {})
    })
    await scrollFeedToBottom()
  } catch {
    // 失败信息已由 composer 自带错误处理呈现，此处忽略以免阻断 UI。
  }
}

async function submitHomeCardAction(action) {
  return await submitCardAction({
    ...action
  })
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

watch(
  () => [route.query.source_card_id, route.query.card_id, chatMessages.value.length].join(':'),
  () => void openWorkspaceCardFromRoute(),
  { immediate: true }
)

watch(
  () => activeWorkspaceRecord.value?.messageId || '',
  (messageId) => {
    if (!activeWorkspaceCardId.value || !messageId) return
    if (!activeWorkspaceMessageId.value) {
      activeWorkspaceMessageId.value = messageId
    }
    if (pendingWorkspaceCard.value) {
      clearPendingWorkspaceCard()
    }
  }
)

watch(
  () => timelineItems.value.find((item) => item.focusHint)?.id || '',
  (itemId) => {
    if (itemId && !activeTimelineItemId.value) {
      activeTimelineItemId.value = itemId
    }
  },
  { immediate: true }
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
            <ExamCountdownBadge
              v-if="currentExamCode"
              class="agent-countdown"
              :exam-code="currentExamCode"
            />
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

          <div ref="feedRef" class="chat-feed learn-soft-scroll" :data-workspace-focus="Boolean(activeWorkspaceCard)">
            <p v-if="chatThreadErrorText" class="inline-error">{{ chatThreadErrorText }}</p>
            <p v-if="homeCancelErrorText" class="inline-error">{{ homeCancelErrorText }}</p>

          <CardWorkspacePanel
            v-if="activeWorkspaceCard && activeWorkspaceRenderer"
            :card="activeWorkspaceCard"
            :renderer="activeWorkspaceRenderer"
            :summary="activeWorkspaceSummary"
            :submit-action="submitHomeCardAction"
            :start-practice-task="startPracticeTask"
            :start-review-task="startReviewTask"
            :ask-current-card="askActiveWorkspaceCard"
            @close="closeWorkspaceCard"
          >
            <div class="workspace-thread">
              <p v-if="!focusedWorkspaceMessages.length" class="workspace-empty-note">
                你可以直接在底部输入框继续问这张卡。
              </p>
              <MessageItem
                v-for="message in focusedWorkspaceMessages"
                :id="`workspace-${messageDomId(message.id)}`"
                :key="`workspace-${message.id}`"
                :message="message"
                :submit-card-action="submitHomeCardAction"
                :start-practice-task="startPracticeTask"
                :start-review-task="startReviewTask"
                workspace-expandable
                :workspace-active-card-id="activeWorkspaceCardId"
                @select-chip="onChipSelect"
                @open-workspace-card="openWorkspaceCard"
              />
            </div>
          </CardWorkspacePanel>

          <div v-else-if="!chatMessages.length" class="empty-state">
            <p class="empty-title">等待首条消息</p>
            <p class="empty-body">
              登录后会自动创建或复用 home thread，并连接事件流。
            </p>
          </div>

          <template v-else>
            <MessageItem
              v-for="message in chatMessages"
              :id="messageDomId(message.id)"
              :key="message.id"
              :class="{ flashing: flashMessageId === message.id }"
              :data-message-id="message.id"
              :message="message"
              :submit-card-action="submitHomeCardAction"
              :start-practice-task="startPracticeTask"
              :start-review-task="startReviewTask"
              workspace-expandable
              :workspace-active-card-id="activeWorkspaceCardId"
              @select-chip="onChipSelect"
              @open-workspace-card="openWorkspaceCard"
            />
          </template>
        </div>

        <form class="home-composer" @submit.prevent="sendHomeQuestion">
          <p v-if="homeComposerErrorText" class="composer-error">{{ homeComposerErrorText }}</p>
          <div v-if="workspaceComposerContext" class="composer-context">
            <span>{{ workspaceComposerContext }}</span>
            <button type="button" @click="closeWorkspaceCard({ restore: false })">退出</button>
          </div>
          <div class="composer-bar">
            <button type="button" class="composer-icon" tabindex="-1" aria-label="附加卡片">
              <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
                <path d="M10.5 4.2 L5.6 9.1 a1.9 1.9 0 1 0 2.7 2.7 L13 7" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </button>
            <textarea
              v-model="composerDraftText"
              ref="composerInputRef"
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
  height: 100vh;
  height: 100dvh;
  min-height: 0;
  overflow: hidden;
  color: var(--agent-ink);
  background:
    radial-gradient(circle at 14% 10%, rgba(24, 95, 165, 0.05), transparent 34%),
    radial-gradient(circle at 86% 82%, rgba(216, 90, 48, 0.045), transparent 36%),
    linear-gradient(180deg, var(--agent-paper) 0%, var(--agent-paper-2) 100%);
  font-family: var(--agent-font-body);
}

.agent-workspace {
  width: min(1320px, 100%);
  height: 100vh;
  height: 100dvh;
  min-height: 0;
  margin: 0 auto;
  padding: 1.35rem;
  display: grid;
  grid-template-columns: 340px minmax(0, 1fr);
  gap: 1rem;
  overflow: hidden;
}

.agent-chat-shell {
  min-width: 0;
  min-height: 0;
  height: 100%;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-lg);
  background: var(--agent-white);
  overflow: hidden;
  box-shadow: var(--agent-shadow-soft);
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 1rem 1.25rem;
  border-bottom: 1px solid var(--agent-line);
  background: linear-gradient(180deg, var(--agent-white) 0%, rgba(250, 247, 240, 0.62) 100%);
}

.chat-title {
  min-width: 0;
}

.chat-title h1 {
  margin: 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.26rem;
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.01em;
}

.subline {
  margin: 0.32rem 0 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem 0.6rem;
  color: var(--agent-ink-3);
  font-size: 0.78rem;
}

.dot-sep {
  color: var(--agent-line);
}

.header-pill {
  font-size: 0.74rem;
}

.chat-actions {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}

.agent-countdown {
  height: 2rem;
}

.pill-btn,
.icon-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  min-height: 2rem;
  padding: 0 0.85rem;
  border-radius: 999px;
  border: 1px solid var(--agent-line);
  background: var(--agent-paper);
  color: var(--agent-ink);
  font-size: 0.78rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
}

.pill-btn:hover:not(:disabled),
.icon-btn:hover:not(:disabled) {
  background: var(--agent-paper-2);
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
  overscroll-behavior: contain;
  display: grid;
  align-content: start;
  gap: 1.15rem;
  padding: 1.1rem 1.4rem 1.2rem;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(250, 247, 240, 0.42) 100%);
}

.chat-feed[data-workspace-focus='true'] {
  align-content: stretch;
  gap: 0;
}

.workspace-thread {
  display: grid;
  gap: 0.9rem;
  min-width: 0;
}

.workspace-empty-note {
  margin: 0;
  padding: 0.82rem 0.9rem;
  border: 1px dashed var(--agent-line);
  border-radius: var(--agent-radius-md);
  background: var(--agent-paper);
  color: var(--agent-ink-3);
  font-size: 0.88rem;
  text-align: center;
}

.empty-state {
  display: grid;
  gap: 0.25rem;
  align-content: center;
  min-height: 16rem;
  border: 1px dashed color-mix(in srgb, var(--agent-line) 70%, var(--agent-ink-4));
  border-radius: var(--agent-radius-lg);
  background: var(--agent-paper);
  color: var(--agent-ink-3);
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
  color: var(--agent-ink);
  font-size: 0.96rem;
  font-weight: 800;
}

.empty-body {
  font-size: 0.88rem;
}

.inline-error,
.composer-error {
  padding: 0.7rem 0.85rem;
  border-radius: var(--agent-radius-md);
  background: var(--agent-alert-bg);
  color: var(--agent-alert);
  font-size: 0.86rem;
}

.home-composer {
  position: relative;
  z-index: 1;
  display: grid;
  gap: 0.45rem;
  padding: 0.85rem 1.2rem 1rem;
  border-top: 1px solid var(--agent-line);
  background: var(--agent-white);
}

.composer-context {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.65rem;
  min-width: 0;
  padding: 0.48rem 0.65rem;
  border: 1px solid color-mix(in srgb, var(--agent-plan) 24%, var(--agent-line));
  border-radius: 999px;
  background: color-mix(in srgb, var(--agent-plan-bg) 72%, var(--agent-white));
  color: var(--agent-ink);
  font-size: 0.8rem;
  font-weight: 700;
}

.composer-context span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.composer-context button {
  flex: 0 0 auto;
  min-height: 1.55rem;
  padding: 0 0.55rem;
  border: 1px solid var(--agent-line);
  border-radius: 999px;
  background: var(--agent-white);
  color: var(--agent-ink);
  font: inherit;
  font-size: 0.74rem;
  cursor: pointer;
}

.composer-context button:hover {
  border-color: var(--agent-ink);
}

.composer-bar {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 0.4rem;
  padding: 0.45rem 0.55rem 0.45rem 0.8rem;
  border: 1px solid var(--agent-line);
  border-radius: 999px;
  background: var(--agent-paper);
  transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
}

.composer-bar:focus-within {
  border-color: color-mix(in srgb, var(--agent-plan) 34%, var(--agent-line));
  background: var(--agent-white);
  box-shadow: 0 0 0 3px rgba(24, 95, 165, 0.1);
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
  color: var(--agent-ink-3);
  cursor: default;
}

.composer-icon:hover {
  color: var(--agent-ink);
  background: var(--agent-paper-2);
}

.home-composer textarea {
  width: 100%;
  max-height: 8rem;
  min-height: 1.85rem;
  resize: none;
  padding: 0.32rem 0.2rem;
  border: 0;
  background: transparent;
  color: var(--agent-ink);
  font: inherit;
  font-size: 0.94rem;
  line-height: 1.45;
}

.home-composer textarea:focus {
  outline: none;
}

.home-composer textarea::placeholder {
  color: var(--agent-ink-4);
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
  background: var(--agent-ink);
  color: var(--agent-paper);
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
  background: var(--agent-warn);
}

.composer-hint {
  text-align: center;
  color: var(--agent-ink-4);
  font-size: 0.74rem;
}

@media (max-width: 960px) {
  .agent-workspace {
    padding: 0.85rem;
    grid-template-columns: 1fr;
    grid-template-rows: clamp(13rem, 32vh, 20rem) minmax(0, 1fr);
    grid-template-rows: clamp(13rem, 32dvh, 20rem) minmax(0, 1fr);
  }

  .agent-chat-shell {
    min-height: 0;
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
    grid-template-rows: clamp(11.5rem, 28vh, 15rem) minmax(0, 1fr);
    grid-template-rows: clamp(11.5rem, 28dvh, 15rem) minmax(0, 1fr);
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

  .composer-bar {
    grid-template-columns: auto minmax(0, 1fr) auto;
  }

  .composer-bar .composer-icon:nth-of-type(2) {
    display: none;
  }
}
</style>
