import { requestJson } from './apiClient'

export async function fetchOverviewStats({ year } = {}) {
  return await requestJson('/api/v1/stats/overview', {
    auth: true,
    query: year ? { year: String(year) } : undefined,
    defaultErrorMessage: '获取学习统计失败，请稍后重试'
  })
}
