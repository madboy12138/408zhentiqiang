const TYPE_META = {
  plan_card: { kicker: '计划', tone: 'plan', ctaLabel: '查看详情', ctaTone: 'primary' },
  diagnostic_test: { kicker: '测试', tone: 'test', ctaLabel: '开始测试', ctaTone: 'warning' },
  self_assessment: { kicker: '测试', tone: 'test', ctaLabel: '开始自评', ctaTone: 'warning' },
  practice_question: { kicker: '练习', tone: 'test', ctaLabel: '开始练习', ctaTone: 'warning' },
  practice_summary: { kicker: '练习', tone: 'test', ctaLabel: '查看总结', ctaTone: 'primary' },
  review_question: { kicker: '错题', tone: 'wrong', ctaLabel: '开始复习', ctaTone: 'warning' },
  review_summary: { kicker: '错题', tone: 'wrong', ctaLabel: '查看总结', ctaTone: 'primary' },
  wrong_book_card: { kicker: '错题', tone: 'wrong', ctaLabel: '查看错题', ctaTone: 'primary' },
  daily_retrospective: { kicker: '复盘', tone: 'review', ctaLabel: '查看复盘', ctaTone: 'primary' },
  concept_explanation_card: { kicker: '阅读', tone: 'reading', ctaLabel: '查看讲解', ctaTone: 'primary' },
  greeting: { kicker: '消息', tone: 'reading', ctaLabel: '展开', ctaTone: 'neutral' },
  home_ask_agent_card: { kicker: '提问', tone: 'reading', ctaLabel: '展开对话', ctaTone: 'neutral' },
  onboarding_welcome: { kicker: '引导', tone: 'plan', ctaLabel: '开始', ctaTone: 'primary' }
}

const DEFAULT_META = { kicker: '卡片', tone: 'muted', ctaLabel: '展开', ctaTone: 'neutral' }

const FALLBACK_TITLES = {
  plan_card: '学习计划',
  diagnostic_test: '基础诊断',
  self_assessment: '基础自评',
  practice_question: '练习题',
  practice_summary: '练习总结',
  review_question: '错题复习',
  review_summary: '复习总结',
  wrong_book_card: '错题提醒',
  daily_retrospective: '今日复盘',
  concept_explanation_card: '概念解释',
  greeting: '今日问候',
  home_ask_agent_card: '向 Agent 提问',
  onboarding_welcome: '开始学习助手'
}

function firstText(...values) {
  for (const value of values) {
    const text = String(value ?? '').trim()
    if (text) return text
  }
  return ''
}

function truncate(value, maxLength = 42) {
  const text = String(value ?? '').trim()
  if (!text) return ''
  if (text.length <= maxLength) return text
  return `${text.slice(0, maxLength)}...`
}

function resolveTitle(card) {
  const payload = card?.payload || {}
  const explicit = firstText(
    payload.title,
    payload.plan_task_title,
    payload.topic,
    payload.point_name,
    payload.local_date
  )
  if (explicit) return truncate(explicit, 32)
  return FALLBACK_TITLES[String(card?.card_type || '')] || '学习卡片'
}

function resolveSubtitle(card) {
  const payload = card?.payload || {}
  const taskCount = Array.isArray(payload.tasks) ? `共 ${payload.tasks.length} 项任务` : ''
  const questionProgress = payload.total_questions
    ? `${payload.sequence_number || 1}/${payload.total_questions} 题`
    : ''
  const subject = firstText(payload.subject, payload.section, payload.chapter)
  const summary = firstText(
    payload.hint,
    payload.rationale,
    payload.next_suggestion,
    subject,
    taskCount,
    questionProgress
  )
  return truncate(summary, 48)
}

function resolveDurationLabel(card) {
  const payload = card?.payload || {}
  const minutes = Number(payload.estimated_minutes || payload.duration_minutes || 0)
  if (minutes > 0) return `${minutes} min`
  const days = Number(payload.total_days || payload.day_count || 0)
  if (days > 0) return `${days} 天`
  const total = Number(payload.total_questions || 0)
  if (total > 0) return `${total} 题`
  return ''
}

export function getCardSummary(card) {
  const cardType = String(card?.card_type || '')
  const meta = TYPE_META[cardType] || DEFAULT_META
  return {
    kicker: meta.kicker,
    tone: meta.tone,
    ctaLabel: meta.ctaLabel,
    ctaTone: meta.ctaTone,
    title: resolveTitle(card),
    subtitle: resolveSubtitle(card),
    durationLabel: resolveDurationLabel(card)
  }
}
