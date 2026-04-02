import { requestJson } from '../services/apiClient'

function normalizeGuide(payload) {
  const guide = payload?.guide
  return {
    guide: guide
      ? {
          guideUid: String(guide.guideUid || ''),
          kind: String(guide.kind || ''),
          subject: String(guide.subject || ''),
          chapterNumber: String(guide.chapterNumber || ''),
          pointId: String(guide.pointId || ''),
          title: String(guide.title || ''),
          summary: String(guide.summary || ''),
          contentMarkdown: String(guide.contentMarkdown || '')
        }
      : null,
    resolvedKind: String(payload?.resolvedKind || ''),
    hasExactMatch: Boolean(payload?.hasExactMatch)
  }
}

export async function resolveKnowledgeGuide({ subject, chapterId = '', pointId = '' }) {
  const payload = await requestJson('/api/v1/guides/resolve', {
    query: {
      subject: String(subject || ''),
      ...(chapterId ? { chapter_id: String(chapterId) } : {}),
      ...(pointId ? { point_id: String(pointId) } : {})
    },
    defaultErrorMessage: '获取知识点讲解失败，请稍后重试'
  })

  return normalizeGuide(payload)
}
