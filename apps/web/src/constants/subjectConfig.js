import { getExamDefinition } from '@408zhentiqiang/frontend-shared/exams'

const sectionPresentationMap = {
  ds: { icon: '🧩', tone: 'ds' },
  co: { icon: '🧠', tone: 'co' },
  os: { icon: '⚙️', tone: 'os' },
  cn: { icon: '🌐', tone: 'cn' },
  math: { icon: '∑', tone: 'math' },
  advanced_math: { icon: '∫', tone: 'advanced_math' },
  linear_algebra: { icon: '⊞', tone: 'linear_algebra' },
  probability: { icon: 'P', tone: 'probability' },
  logic: { icon: '◎', tone: 'logic' },
  writing: { icon: '✍', tone: 'writing' },
  principles: { icon: '📘', tone: 'principles' },
  cn_history: { icon: '🏯', tone: 'cn_history' },
  foreign_history: { icon: '🏛', tone: 'foreign_history' },
  psychology: { icon: '🧠', tone: 'psychology' }
}

function normalizeToken(value) {
  return String(value || '').trim()
}

function buildSectionConfig(examCode) {
  const definition = getExamDefinition(examCode)
  const sections = Array.isArray(definition?.sections) ? definition.sections : []
  return sections.map((section) => {
    const sectionCode = normalizeToken(section?.code)
    const presentation = sectionPresentationMap[sectionCode] || {}
    return {
      key: sectionCode,
      name: normalizeToken(section?.label),
      icon: presentation.icon || '#',
      tone: presentation.tone || sectionCode
    }
  })
}

export const learningSubjectConfig = Object.freeze([])

export function getLearningSectionConfig(examCode) {
  return buildSectionConfig(examCode)
}

export function getDefaultLearningSection(examCode) {
  return String(getLearningSectionConfig(examCode)[0]?.key || '').trim()
}

export function getLearningSectionLabel(examCode, sectionCode) {
  const normalizedSectionCode = normalizeToken(sectionCode)
  return (
    getLearningSectionConfig(examCode).find((section) => section.key === normalizedSectionCode)?.name ||
    normalizedSectionCode
  )
}
