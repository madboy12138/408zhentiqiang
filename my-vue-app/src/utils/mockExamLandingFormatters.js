export const emptyOverall = {
  endedSessionCount: 0,
  averageObjectiveScore: 0,
  averageObjectiveAccuracy: 0,
  averageDurationMinutes: 0,
  bestObjectiveScore: 0,
  bestObjectiveTotalScore: 0,
  bestYear: 0,
  latestObjectiveScore: 0,
  latestObjectiveTotalScore: 0,
  latestYear: 0,
  latestSubmittedAt: '',
  latestUsedMinutes: 0,
  recentTrendDelta: 0
}

export function formatScore(score, total) {
  const s = Number(score || 0)
  const t = Number(total || 0)
  return t ? `${s}/${t}` : `${s}`
}

export function formatDateTime(value) {
  const timestamp = Date.parse(value || '')
  if (!Number.isFinite(timestamp)) return '暂无记录'
  return new Intl.DateTimeFormat('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).format(timestamp)
}

export function formatMinutesCompact(value) {
  const minutes = Number(value || 0)
  if (!minutes) return '--'
  return `${Math.floor(minutes / 60)}:${String(Math.round(minutes % 60)).padStart(2, '0')}`
}

export function formatMinutesLong(value) {
  const minutes = Number(value || 0)
  if (!minutes) return '暂无数据'
  const hour = Math.floor(minutes / 60)
  const minute = Math.round(minutes % 60)
  if (!hour) return `${minute} 分钟`
  return minute ? `${hour} 小时 ${minute} 分` : `${hour} 小时`
}

export function formatDelta(value) {
  const numeric = Number(value || 0)
  if (!numeric) return '持平'
  return `${numeric > 0 ? '+' : ''}${numeric}`
}

export function trendTone(value) {
  const numeric = Number(value || 0)
  if (numeric >= 5) return 'up'
  if (numeric <= -5) return 'down'
  return 'flat'
}

export function trendGlyph(value) {
  const tone = trendTone(value)
  if (tone === 'up') return '↗'
  if (tone === 'down') return '↘'
  return '→'
}

export function toneColor(tone) {
  if (tone === 'active') return '#2563eb'
  if (tone === 'processing') return '#2563eb'
  if (tone === 'review') return '#b45309'
  if (tone === 'fresh') return '#4f46e5'
  if (tone === 'warning') return '#d97706'
  if (tone === 'good') return '#059669'
  if (tone === 'alert') return '#dc2626'
  if (tone === 'stable') return '#475569'
  return '#94a3b8'
}
