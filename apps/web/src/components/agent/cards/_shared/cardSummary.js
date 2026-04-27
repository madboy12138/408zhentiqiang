const TYPE_META = {
  plan_card: { kicker: '计划', tone: 'plan', ctaLabel: '查看详情', ctaTone: 'primary' },
  diagnostic_test: { kicker: '测试', tone: 'test', ctaLabel: '开始测试', ctaTone: 'warning' },
  self_assessment: { kicker: '自评', tone: 'test', ctaLabel: '开始自评', ctaTone: 'warning' },
  question_card: { kicker: '题目', tone: 'test', ctaLabel: '继续答题', ctaTone: 'warning' },
  practice_question: { kicker: '题目', tone: 'test', ctaLabel: '开始练习', ctaTone: 'warning' },
  review_question: { kicker: '题目', tone: 'wrong', ctaLabel: '开始复习', ctaTone: 'warning' },
  session_summary: { kicker: '总结', tone: 'test', ctaLabel: '查看总结', ctaTone: 'primary' },
  practice_summary: { kicker: '总结', tone: 'test', ctaLabel: '查看总结', ctaTone: 'primary' },
  review_summary: { kicker: '总结', tone: 'wrong', ctaLabel: '查看总结', ctaTone: 'primary' },
  wrong_book_card: { kicker: '错题', tone: 'wrong', ctaLabel: '查看错题', ctaTone: 'primary' },
  plan_adjustment_card: { kicker: '建议', tone: 'plan', ctaLabel: '查看建议', ctaTone: 'primary' },
  daily_retrospective: { kicker: '复盘', tone: 'review', ctaLabel: '查看复盘', ctaTone: 'primary' },
  concept_explanation_card: { kicker: '讲解', tone: 'reading', ctaLabel: '查看讲解', ctaTone: 'primary' }
}

const DEFAULT_META = { kicker: '卡片', tone: 'muted', ctaLabel: '展开', ctaTone: 'neutral' }

const SCOPE_LABELS = {
  user: '总调度',
  goal: '本目标',
  subject: '本学科'
}

const DIAGNOSTIC_SECTION_LABELS = {
  DS: '数据结构',
  CO: '计组',
  OS: '操统',
  CN: '计网'
}

const SELF_ASSESSMENT_SECTIONS = ['DS', 'CO', 'OS', 'CN']

const FALLBACK_TITLES = {
  plan_card: '学习计划',
  diagnostic_test: '基础诊断',
  self_assessment: '基础自评',
  question_card: '题目',
  practice_question: '练习题',
  practice_summary: '练习总结',
  review_question: '错题复习',
  review_summary: '复习总结',
  session_summary: '会话总结',
  wrong_book_card: '错题提醒',
  plan_adjustment_card: '待确认计划建议',
  daily_retrospective: '今日复盘',
  concept_explanation_card: '概念解释'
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
  const cardType = String(card?.card_type || '')
  if (cardType === 'daily_retrospective') {
    if (payload.title) return truncate(String(payload.title), 32)
    return '今日复盘'
  }
  const explicit = firstText(
    payload.title,
    payload.plan_task_title,
    payload.topic,
    payload.point_name
  )
  if (explicit) return truncate(explicit, 32)
  return FALLBACK_TITLES[cardType] || '学习卡片'
}

function todayIsoDate(now = new Date()) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}

function collectPlanDays(payload) {
  const tasks = Array.isArray(payload?.tasks) ? payload.tasks : []
  const byDate = new Map()
  for (const task of tasks) {
    const date = String(task?.date || '').trim()
    if (!date) continue
    if (!byDate.has(date)) byDate.set(date, [])
    byDate.get(date).push(task)
  }
  return { sortedDates: Array.from(byDate.keys()).sort(), tasksByDate: byDate }
}

function countPlanDays(payload) {
  if (String(payload?.mode || '') === 'long_term') {
    const phases = Array.isArray(payload?.phases) ? payload.phases : []
    if (phases.length > 0) return phases.length
  }
  const { sortedDates } = collectPlanDays(payload)
  if (sortedDates.length > 0) return sortedDates.length
  return Number(payload?.total_days || payload?.day_count || 0)
}

function resolvePlanCardSubtitle(payload) {
  if (String(payload?.mode || '') === 'long_term') {
    const phases = Array.isArray(payload?.phases) ? payload.phases : []
    const firstPhase = phases[0] || {}
    return truncate(firstText(firstPhase.phase_name, payload.rationale, '长期路径'), 48)
  }
  const { sortedDates, tasksByDate } = collectPlanDays(payload)
  const scopeLabel = SCOPE_LABELS[String(payload.scope || 'goal')] || ''
  if (sortedDates.length === 0) {
    return truncate(scopeLabel, 48)
  }
  const todayIso = todayIsoDate()
  let currentIdx = sortedDates.findIndex((d) => d >= todayIso)
  if (currentIdx === -1) currentIdx = 0
  const currentDate = sortedDates[currentIdx]
  const dayLabel = `Day ${currentIdx + 1}`
  const todaysTasks = tasksByDate.get(currentDate) || []
  const sampleTask =
    todaysTasks.find((t) => !t?.completed && !t?.completed_at) || todaysTasks[0] || null
  const section = firstText(sampleTask?.section, sampleTask?.title)
  return truncate([dayLabel, section].filter(Boolean).join(' · '), 48)
}

function resolveDiagnosticSubtitle(card) {
  const payload = card?.payload || {}
  const state = String(card?.state || '')
  const questions = Array.isArray(payload.questions) ? payload.questions : []
  if (state === 'completed') {
    const stats = payload.stats || {}
    const correct = Number(stats.correct_count ?? 0)
    const total = Number(stats.question_count ?? questions.length ?? 0)
    if (total > 0) return `正确 ${correct}/${total}`
  }
  const total = questions.length
  const progress = total > 0 ? `${total} 题` : ''
  const sections = Array.from(
    new Set(questions.map((q) => String(q?.section || '').trim()).filter(Boolean))
  ).map((code) => DIAGNOSTIC_SECTION_LABELS[code] || code)
  const sectionMix = sections.length > 0 ? sections.join('·') : ''
  return truncate([progress, sectionMix].filter(Boolean).join(' · '), 48)
}

function resolveSelfAssessmentSubtitle(card) {
  const state = String(card?.state || '')
  if (state === 'completed') return '✓ 已保存'
  return SELF_ASSESSMENT_SECTIONS.map((code) => DIAGNOSTIC_SECTION_LABELS[code] || code).join('·')
}

function resolveConceptSubtitle(card) {
  const payload = card?.payload || {}
  const subject = firstText(payload.subject)
  const chapter = firstText(payload.chapter)
  const inPlan = Boolean(payload.in_today_plan) ? '今日计划' : ''
  const parts = [inPlan, subject, chapter].filter(Boolean)
  if (parts.length > 0) return truncate(parts.join(' · '), 48)
  const knowledgePoints = Array.isArray(payload.knowledge_points) ? payload.knowledge_points : []
  if (knowledgePoints.length > 0) return `${knowledgePoints.length} 个知识点`
  return ''
}

function sumRetrospectiveMinutes(payload) {
  const segments = payload?.segments || {}
  const headerMinutes = Number(segments.header?.total_minutes || 0)
  if (headerMinutes > 0) return headerMinutes
  let total = 0
  for (const segment of Object.values(segments)) {
    const m = Number(segment?.total_minutes ?? segment?.minutes ?? 0)
    if (m > 0) total += m
  }
  return total
}

function resolveRetrospectiveSubtitle(card) {
  const payload = card?.payload || {}
  const localDate = firstText(payload.local_date)
  const minutes = sumRetrospectiveMinutes(payload)
  const minutesLabel = minutes > 0 ? `${minutes} min` : ''
  const parts = [localDate, minutesLabel].filter(Boolean)
  if (parts.length > 0) return truncate(parts.join(' · '), 48)
  const state = String(card?.state || '')
  if (state === 'pending') return '生成中…'
  if (Boolean(payload.summary_error) || state === 'error') return '生成失败，可重试'
  return '今日学习证据'
}

function resolveWrongBookSubtitle(card) {
  const payload = card?.payload || {}
  const due = Number(payload.due_today_count || 0)
  const total = Number(payload.total_open_count || 0)
  if (total === 0 && due === 0) return '暂无可复习错题'
  return `今日到期 ${due} / 总量 ${total}`
}

function resolvePlanAdjustmentSubtitle(card) {
  const payload = card?.payload || {}
  const count = Number(payload.pending_count || 0)
  if (count <= 0) return '暂无待确认建议'
  const candidates = Array.isArray(payload.candidates) ? payload.candidates : []
  const first = candidates[0] || {}
  if (String(first.kind || '') === 'load_reduction') {
    const minutes = Number(first.estimated_minutes_delta || 0)
    const minuteLabel = minutes > 0 ? `减少 ${minutes} 分钟` : ''
    return truncate([`${count} 项待确认`, firstText(first.title), minuteLabel].filter(Boolean).join(' · '), 48)
  }
  if (String(first.kind || '') === 'review_group' || Boolean(first.is_group)) {
    const metrics = first.metrics || {}
    const questionCount = Array.isArray(first.question_uids) ? first.question_uids.length : Number(metrics.question_count || 0)
    const questionLabel = questionCount > 0 ? `${questionCount} 道错题` : ''
    return truncate([`${count} 项待确认`, firstText(first.point_name, first.title), questionLabel].filter(Boolean).join(' · '), 48)
  }
  const title = firstText(first.title)
  const date = firstText(first.target_date)
  return truncate([`${count} 项待确认`, title, date].filter(Boolean).join(' · '), 48)
}

function resolveQuestionSubtitle(card) {
  const payload = card?.payload || {}
  const sequence = Number(payload.sequence_number || 0)
  const total = Number(payload.total_questions || 0)
  const progress = total > 0 ? `${sequence || 1}/${total}` : ''
  const section = firstText(payload.section, payload.subject, payload.chapter)
  const state = String(card?.state || '')
  const stateHint =
    state === 'submitted'
      ? Boolean(payload.correct)
        ? '已答对'
        : '已答错'
      : ''
  const parts = [progress, section, stateHint].filter(Boolean)
  return truncate(parts.join(' · '), 48)
}

function formatSummaryDuration(timeSpentMs) {
  const totalSeconds = Math.max(Math.round(Number(timeSpentMs || 0) / 1000), 0)
  if (totalSeconds <= 0) return ''
  if (totalSeconds < 60) return `${totalSeconds} 秒`
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  if (seconds === 0) return `${minutes} 分钟`
  return `${minutes} 分 ${seconds} 秒`
}

function resolveSummarySubtitle(card) {
  const payload = card?.payload || {}
  const correct = Number(payload.correct || 0)
  const total = Number(payload.total || 0)
  const score = total > 0 ? `正确 ${correct}/${total}` : ''
  const duration = formatSummaryDuration(payload.time_spent_ms)
  const durationLabel = duration ? `用时 ${duration}` : ''
  const parts = [score, durationLabel].filter(Boolean)
  if (parts.length > 0) return truncate(parts.join(' · '), 48)
  const accuracyPercent = Math.round(Number(payload.accuracy || 0) * 100)
  if (accuracyPercent > 0) return `正确率 ${accuracyPercent}%`
  return ''
}

function resolveSubtitle(card) {
  const payload = card?.payload || {}
  const cardType = String(card?.card_type || '')
  if (cardType === 'plan_card') return resolvePlanCardSubtitle(payload)
  if (cardType === 'diagnostic_test') return resolveDiagnosticSubtitle(card)
  if (cardType === 'self_assessment') return resolveSelfAssessmentSubtitle(card)
  if (cardType === 'concept_explanation_card') return resolveConceptSubtitle(card)
  if (cardType === 'daily_retrospective') return resolveRetrospectiveSubtitle(card)
  if (cardType === 'wrong_book_card') return resolveWrongBookSubtitle(card)
  if (cardType === 'plan_adjustment_card') return resolvePlanAdjustmentSubtitle(card)
  if (cardType === 'practice_question' || cardType === 'review_question' || cardType === 'question_card') {
    return resolveQuestionSubtitle(card)
  }
  if (
    cardType === 'practice_summary' ||
    cardType === 'review_summary' ||
    cardType === 'session_summary'
  ) {
    return resolveSummarySubtitle(card)
  }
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
  const cardType = String(card?.card_type || '')
  if (cardType === 'plan_card') {
    if (String(payload?.mode || '') === 'long_term') {
      const phases = Array.isArray(payload?.phases) ? payload.phases : []
      if (phases.length > 0) return `${phases.length} 阶段`
    }
    const dayCount = countPlanDays(payload)
    if (dayCount > 0) return `${dayCount} 天`
    return ''
  }
  if (cardType === 'diagnostic_test') {
    const questions = Array.isArray(payload.questions) ? payload.questions : []
    if (questions.length > 0) return `${questions.length} 题`
    return ''
  }
  if (cardType === 'self_assessment') {
    const entries = payload.entries || {}
    const filled = SELF_ASSESSMENT_SECTIONS.filter((s) => Boolean(entries[s]?.level)).length
    if (filled > 0 && filled < SELF_ASSESSMENT_SECTIONS.length) {
      return `${filled}/${SELF_ASSESSMENT_SECTIONS.length} 科`
    }
    return `${SELF_ASSESSMENT_SECTIONS.length} 科`
  }
  if (cardType === 'wrong_book_card') {
    const due = Number(payload.due_today_count || 0)
    if (due > 0) return `今日 ${due}`
    const total = Number(payload.total_open_count || 0)
    if (total > 0) return `${total} 题`
    return ''
  }
  if (cardType === 'plan_adjustment_card') {
    const count = Number(payload.pending_count || 0)
    if (count > 0) return `${count} 项`
    return ''
  }
  if (cardType === 'practice_question' || cardType === 'review_question' || cardType === 'question_card') {
    const total = Number(payload.total_questions || 0)
    if (total > 0) {
      const sequence = Number(payload.sequence_number || 0) || 1
      return `${sequence}/${total} 题`
    }
    return ''
  }
  if (cardType === 'practice_summary' || cardType === 'review_summary' || cardType === 'session_summary') {
    const duration = formatSummaryDuration(payload.time_spent_ms)
    if (duration) return duration
    return ''
  }
  if (cardType === 'daily_retrospective') {
    const minutes = sumRetrospectiveMinutes(payload)
    if (minutes > 0) return `${minutes} min`
    return ''
  }
  if (cardType === 'concept_explanation_card') {
    const knowledgePoints = Array.isArray(payload.knowledge_points) ? payload.knowledge_points : []
    if (knowledgePoints.length > 0) return `${knowledgePoints.length} 知识点`
    return ''
  }
  const minutes = Number(payload.estimated_minutes || payload.duration_minutes || 0)
  if (minutes > 0) return `${minutes} min`
  const days = Number(payload.total_days || payload.day_count || 0)
  if (days > 0) return `${days} 天`
  const total = Number(payload.total_questions || 0)
  if (total > 0) return `${total} 题`
  return ''
}

function resolveMeta(card) {
  const cardType = String(card?.card_type || '')
  const base = TYPE_META[cardType] || DEFAULT_META
  if (cardType === 'question_card') {
    if (String(card?.state || '') === 'submitted') {
      return {
        ...base,
        tone: String(card?.payload?.context || '') === 'review' ? 'wrong' : base.tone,
        ctaLabel: '查看解析',
        ctaTone: 'primary'
      }
    }
    const context = String(card?.payload?.context || 'practice')
    if (context === 'review') return { ...base, tone: 'wrong', ctaLabel: '开始复习' }
    return base
  }
  if (cardType === 'session_summary') {
    const mode = String(card?.payload?.mode || 'practice_summary')
    if (mode === 'review_summary') return { ...base, tone: 'wrong' }
    return base
  }
  if (cardType === 'diagnostic_test') {
    if (String(card?.state || '') === 'completed') {
      return { ...base, ctaLabel: '查看结果', ctaTone: 'primary' }
    }
    return base
  }
  if (cardType === 'self_assessment') {
    if (String(card?.state || '') === 'completed') {
      return { ...base, ctaLabel: '查看自评', ctaTone: 'primary' }
    }
    return base
  }
  if (cardType === 'wrong_book_card') {
    const due = Number(card?.payload?.due_today_count || 0)
    const state = String(card?.state || '')
    if (state === 'dismissed' || due === 0) {
      return { ...base, ctaLabel: '查看错题', ctaTone: 'primary' }
    }
    return { ...base, ctaLabel: '开始复习', ctaTone: 'warning' }
  }
  if (
    cardType === 'practice_question' ||
    cardType === 'review_question' ||
    cardType === 'question_card'
  ) {
    if (String(card?.state || '') === 'submitted') {
      return { ...base, ctaLabel: '查看解析', ctaTone: 'primary' }
    }
    return base
  }
  if (cardType === 'daily_retrospective') {
    const state = String(card?.state || '')
    if (state === 'pending') return { ...base, ctaLabel: '生成中…', ctaTone: 'neutral' }
    if (Boolean(card?.payload?.summary_error) || state === 'error') {
      return { ...base, ctaLabel: '重试生成', ctaTone: 'warning' }
    }
    return base
  }
  if (cardType === 'plan_adjustment_card') {
    const count = Number(card?.payload?.pending_count || 0)
    if (count <= 0 || String(card?.state || '') === 'completed') {
      return { ...base, ctaLabel: '查看建议', ctaTone: 'neutral' }
    }
    return base
  }
  return base
}

function resolveVersionBadge(card) {
  const payload = card?.payload || {}
  const version = Number(payload.version || 0)
  const previousId = String(payload.previous_version_id || '').trim()
  if (version > 1 || previousId) return '已更新'
  return ''
}

function normalizeOriginRef(ref) {
  if (!ref || typeof ref !== 'object') return null
  const refType = firstText(ref.ref_type, ref.type)
  const refId = firstText(ref.ref_id, ref.id)
  const id = firstText(ref.id)
  const label = firstText(ref.label, id, refId, refType)
  if (!label && !refType && !refId && !id) return null
  return {
    ref_type: refType,
    ref_id: refId,
    id,
    label,
    navigable: Boolean(ref.navigable)
  }
}

function originFallbackLabel(type) {
  if (type === 'single') return '来自一处上下文'
  if (type === 'multi') return '来自多处上下文'
  if (type === 'analytical') return 'Agent 推荐'
  return ''
}

export function resolveOriginTrail(card) {
  const origin = card?.origin || card?.payload?.origin || null
  if (!origin || typeof origin !== 'object') {
    return {
      hasOrigin: false,
      type: null,
      label: '',
      refs: [],
      text: ''
    }
  }

  const typeValue = origin.type === 'single' || origin.type === 'multi' || origin.type === 'analytical'
    ? origin.type
    : null
  const refs = (Array.isArray(origin.refs) ? origin.refs : [])
    .map(normalizeOriginRef)
    .filter(Boolean)
  // When refs exist, their labels already convey the breadcrumb. Only fall back
  // to the abstract "来自一处上下文 / 来自多处上下文 / Agent 推荐" when the
  // origin carries no explicit label *and* no refs.
  const fallbackLabel = refs.length === 0 ? originFallbackLabel(typeValue) : ''
  const label = firstText(origin.label, fallbackLabel)
  const refText = refs.map((ref) => ref.label).filter(Boolean).join(' / ')
  const text = [label, refText].filter(Boolean).join(' · ')

  return {
    hasOrigin: Boolean(label || refs.length > 0),
    type: typeValue,
    label,
    refs,
    text
  }
}

export function getCardSummary(card) {
  const meta = resolveMeta(card)
  return {
    kicker: meta.kicker,
    tone: meta.tone,
    ctaLabel: meta.ctaLabel,
    ctaTone: meta.ctaTone,
    deprecated: Boolean(meta.deprecated),
    title: resolveTitle(card),
    subtitle: resolveSubtitle(card),
    durationLabel: resolveDurationLabel(card),
    versionBadge: resolveVersionBadge(card),
    originTrail: resolveOriginTrail(card)
  }
}
