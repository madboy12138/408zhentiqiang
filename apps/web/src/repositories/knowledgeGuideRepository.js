import { requestJson } from '../services/apiClient'
import { getLearningSectionLabel } from '../constants/subjectConfig'

function normalizeGuide(payload) {
  const guide = payload?.guide
  return {
    guide: guide
      ? {
          guideUid: String(guide.guideUid || ''),
          examCode: String(guide.examCode || ''),
          kind: String(guide.kind || ''),
          section: String(guide.section || guide.subject || ''),
          sectionLabel: getLearningSectionLabel(guide?.examCode, guide?.section || guide?.subject),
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

export async function resolveKnowledgeGuide({ examCode = '', section, chapterId = '', pointId = '' }) {
  const payload = await requestJson('/api/v1/guides/resolve', {
    query: {
      examCode: String(examCode || '').trim(),
      section: String(section || '').trim(),
      ...(chapterId ? { chapter_id: String(chapterId) } : {}),
      ...(pointId ? { point_id: String(pointId) } : {})
    },
    defaultErrorMessage: '获取知识点讲解失败，请稍后重试'
  })

  return normalizeGuide(payload)
}
