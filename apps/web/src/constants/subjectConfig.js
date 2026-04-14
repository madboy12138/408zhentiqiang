import { getExamDefinition, listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'

const sectionPresentationMap = {
  ds: { icon: '🧩', tone: 'ds' },
  co: { icon: '🧠', tone: 'co' },
  os: { icon: '⚙️', tone: 'os' },
  cn: { icon: '🌐', tone: 'cn' },
  math: { icon: '∑', tone: 'math' },
  logic: { icon: '◎', tone: 'logic' },
  writing: { icon: '✍', tone: 'writing' },
  principles: { icon: '📘', tone: 'principles' },
  cn_history: { icon: '🏯', tone: 'cn_history' },
  foreign_history: { icon: '🏛', tone: 'foreign_history' },
  psychology: { icon: '🧠', tone: 'psychology' }
}

const defaultExamCode = String(listExamDefinitions()[0]?.code || '').trim()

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

export const learningSubjectConfig = buildSectionConfig(defaultExamCode)

export function getLearningSectionConfig(examCode) {
  const config = buildSectionConfig(examCode)
  return config.length ? config : learningSubjectConfig
}

export function getDefaultLearningSection(examCode) {
  return String(getLearningSectionConfig(examCode)[0]?.key || learningSubjectConfig[0]?.key || '').trim()
}

export function getLearningSectionLabel(examCode, sectionCode) {
  const normalizedSectionCode = normalizeToken(sectionCode)
  return (
    getLearningSectionConfig(examCode).find((section) => section.key === normalizedSectionCode)?.name ||
    normalizedSectionCode
  )
}
