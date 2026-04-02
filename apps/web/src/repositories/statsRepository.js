import { normalizeOverviewStats } from '../normalizers/overviewStatsNormalizer'
import { requestJson } from '../services/apiClient'

export async function fetchOverviewStats(options = {}) {
  const { year = null } = options
  const payload = await requestJson('/api/v1/stats/overview', {
    auth: true,
    query: year == null ? undefined : { year },
    defaultErrorMessage: '获取学习总览失败，请稍后重试'
  })

  return normalizeOverviewStats(payload)
}
