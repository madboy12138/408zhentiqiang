import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { fetchExamCountdown } from '../repositories/countdownRepository'

const PHASE_BASELINE_MIN_DAYS = 180
const PHASE_STRENGTHEN_MIN_DAYS = 60
const PHASE_SPRINT_MIN_DAYS = 30

const PHASE_LABELS = Object.freeze({
  baseline: '基础夯实',
  strengthen: '强化冲刺',
  sprint: '最后冲刺',
  final: '决战在即',
  today: '今日开考',
  passed: '已开考'
})

// 每 60 秒轻量校正一次本地天数（跨零点刷新）；秒级落沙动画走 CSS keyframes，无需响应式。
const LOCAL_TICK_INTERVAL_MS = 60 * 1000

function parseIsoDateToDate(value) {
  if (!value || typeof value !== 'string') return null
  const parts = value.split('-').map((part) => Number(part))
  if (parts.length !== 3 || parts.some((part) => !Number.isFinite(part))) return null
  const [year, month, day] = parts
  const parsed = new Date(year, month - 1, day)
  if (Number.isNaN(parsed.getTime())) return null
  return parsed
}

function diffInDays(fromDate, toDate) {
  const msPerDay = 24 * 60 * 60 * 1000
  const fromUtc = Date.UTC(fromDate.getFullYear(), fromDate.getMonth(), fromDate.getDate())
  const toUtc = Date.UTC(toDate.getFullYear(), toDate.getMonth(), toDate.getDate())
  return Math.round((toUtc - fromUtc) / msPerDay)
}

function resolvePhase(daysRemaining) {
  if (daysRemaining < 0) return 'passed'
  if (daysRemaining === 0) return 'today'
  if (daysRemaining < PHASE_SPRINT_MIN_DAYS) return 'final'
  if (daysRemaining < PHASE_STRENGTHEN_MIN_DAYS) return 'sprint'
  if (daysRemaining < PHASE_BASELINE_MIN_DAYS) return 'strengthen'
  return 'baseline'
}

export function useExamCountdown(examCodeRef) {
  const loading = ref(false)
  const error = ref(null)
  const examDate = ref(null)
  const startedAt = ref(null)
  const today = ref(new Date())
  const serverPhaseLabel = ref('')
  let tickTimer = 0

  const normalizedExamCode = computed(() => String(examCodeRef?.value || '').trim())

  const daysRemaining = computed(() => {
    if (!examDate.value) return null
    return diffInDays(today.value, examDate.value)
  })
  const daysPersisted = computed(() => {
    if (!startedAt.value) return null
    const delta = diffInDays(startedAt.value, today.value)
    return delta >= 0 ? delta : 0
  })
  const phase = computed(() => {
    if (daysRemaining.value === null) return ''
    return resolvePhase(daysRemaining.value)
  })
  const phaseLabel = computed(() => PHASE_LABELS[phase.value] || serverPhaseLabel.value || '')
  const topProgress = computed(() => {
    // 上沙剩余比例：180 天以上视为满格；临近考试逐渐接近 0。
    if (daysRemaining.value === null || daysRemaining.value <= 0) return 0
    const ratio = Math.min(daysRemaining.value / PHASE_BASELINE_MIN_DAYS, 1)
    return Number(ratio.toFixed(3))
  })
  const bottomProgress = computed(() => {
    // 下沙堆积比例：已坚持 180 天即可填满下半部，继续增加保持满格。
    if (daysPersisted.value === null) return 1 - topProgress.value
    const ratio = Math.min(daysPersisted.value / PHASE_BASELINE_MIN_DAYS, 1)
    return Number(ratio.toFixed(3))
  })
  const ready = computed(() => examDate.value !== null)

  async function load() {
    if (!normalizedExamCode.value) {
      examDate.value = null
      startedAt.value = null
      serverPhaseLabel.value = ''
      return
    }
    loading.value = true
    error.value = null
    try {
      const payload = await fetchExamCountdown({ examCode: normalizedExamCode.value })
      examDate.value = parseIsoDateToDate(payload?.examDate)
      startedAt.value = parseIsoDateToDate(payload?.startedAt)
      serverPhaseLabel.value = String(payload?.phaseLabel || '')
      today.value = new Date()
    } catch (caughtError) {
      error.value = caughtError
      examDate.value = null
      startedAt.value = null
    } finally {
      loading.value = false
    }
  }

  function startTicking() {
    stopTicking()
    tickTimer = window.setInterval(() => {
      today.value = new Date()
    }, LOCAL_TICK_INTERVAL_MS)
  }

  function stopTicking() {
    if (!tickTimer) return
    window.clearInterval(tickTimer)
    tickTimer = 0
  }

  watch(
    normalizedExamCode,
    () => {
      load()
    },
    { immediate: true }
  )

  startTicking()
  onBeforeUnmount(() => {
    stopTicking()
  })

  return {
    loading,
    error,
    ready,
    examDate,
    startedAt,
    daysRemaining,
    daysPersisted,
    phase,
    phaseLabel,
    topProgress,
    bottomProgress,
    reload: load
  }
}
