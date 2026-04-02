import { getSyllabusPointName, getSyllabusTreeBySubject } from '../data/questionBank/syllabus'
import { getSpecialPracticeGroup, getQuestionTypeLabel } from '../question-types/registry'
import { normalizeQuestionStatus } from './questionStatus'

export const specialPracticeSubjectNameMap = {
  ds: '数据结构',
  co: '组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

const subjectPointPrefixMap = {
  ds: 'DS-',
  co: 'CO-',
  os: 'OS-',
  cn: 'CN-'
}

export function getSpecialPracticePointIds(question, subjectKey) {
  const pointIds = Array.isArray(question?.pointIds)
    ? question.pointIds.map((item) => String(item || '').trim()).filter(Boolean)
    : []
  if (!pointIds.length) return ['UNASSIGNED']

  const ownSubjectPrefix = subjectPointPrefixMap[subjectKey] || ''
  const ownSubjectPointIds = ownSubjectPrefix ? pointIds.filter((pointId) => pointId.startsWith(ownSubjectPrefix)) : []

  if (ownSubjectPointIds.length > 0) {
    return ownSubjectPointIds
  }

  return pointIds
}

export function countUniqueQuestions(points) {
  return new Set(points.flatMap((point) => point.questionIds)).size
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

export function highlightSpecialPracticeKeyword(text, keyword) {
  const source = String(text || '')
  const query = String(keyword || '').trim()
  const safeSource = escapeHtml(source)
  if (!query) return safeSource

  const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const pattern = new RegExp(escapedQuery, 'gi')
  return safeSource.replace(pattern, (match) => `<span class="match-highlight">${match}</span>`)
}

export function compareSpecialPracticeQuestionOrder(a, b) {
  const typeRankA = getSpecialPracticeGroup(a?.type) === 'choice' ? 0 : 1
  const typeRankB = getSpecialPracticeGroup(b?.type) === 'choice' ? 0 : 1
  if (typeRankA !== typeRankB) return typeRankA - typeRankB

  const yearDiff = Number(a.year || 0) - Number(b.year || 0)
  if (yearDiff !== 0) return yearDiff

  return Number(a.id || 0) - Number(b.id || 0)
}

export function buildQuestionRangeLabel(questions) {
  if (!questions.length) return ''
  const ids = questions
    .map((question) => Number(question.id || 0))
    .filter((id) => Number.isFinite(id) && id > 0)
    .sort((a, b) => a - b)
  if (!ids.length) return ''
  const min = ids[0]
  const max = ids[ids.length - 1]
  return min === max ? `${min}` : `${min}-${max}`
}

export function buildSpecialPracticeTree({ subjectConfig = [], subjectQuestions = [], currentSubject = 'ds' } = {}) {
  const currentSubjectInfo = (Array.isArray(subjectConfig) ? subjectConfig : []).find((subject) => subject.key === currentSubject)
  const syllabusTree = getSyllabusTreeBySubject(specialPracticeSubjectNameMap[currentSubject] || '')

  const grouped = subjectQuestions.reduce((map, question) => {
    const points = getSpecialPracticePointIds(question, currentSubject)
    points.forEach((pointId) => {
      if (!map[pointId]) map[pointId] = []
      map[pointId].push(question.key)
    })
    return map
  }, {})

  const usedPointIds = new Set()
  const chapters = syllabusTree.chapters.map((chapter) => {
    const points = chapter.points.map((point) => {
      usedPointIds.add(point.id)
      return {
        ...point,
        pointId: point.id,
        questionIds: grouped[point.id] || []
      }
    })

    return {
      ...chapter,
      points,
      pointCount: points.length,
      questionCount: countUniqueQuestions(points)
    }
  })

  const fallbackPoints = Object.entries(grouped)
    .filter(([pointId]) => !usedPointIds.has(pointId))
    .sort((a, b) => a[0].localeCompare(b[0], 'zh-Hans-CN'))
    .map(([pointId, questionIds]) => ({
      id: pointId,
      name: pointId === 'UNASSIGNED' ? '待补知识点' : getSyllabusPointName(pointId),
      pointId,
      questionIds
    }))

  const crossSubjectPoints = fallbackPoints.filter((point) => point.id !== 'UNASSIGNED')
  const unassignedPoints = fallbackPoints.filter((point) => point.id === 'UNASSIGNED')

  if (crossSubjectPoints.length > 0) {
    chapters.push({
      id: `${currentSubject}-chapter-cross`,
      name: '跨学科关联题',
      shortName: '跨学科关联题',
      displayName: '跨学科关联题',
      focus: '这些题的原始知识点标签来自其他学科，先单独收纳，避免落入“未归类章节”。',
      chapterNumber: 'cross',
      points: crossSubjectPoints,
      pointCount: crossSubjectPoints.length,
      questionCount: countUniqueQuestions(crossSubjectPoints)
    })
  }

  if (unassignedPoints.length > 0) {
    chapters.push({
      id: `${currentSubject}-chapter-unassigned`,
      name: '待补知识点',
      shortName: '待补知识点',
      displayName: '待补知识点',
      focus: '这些题暂时缺少可用于专项刷题的本学科知识点标签，后续可继续补录。',
      chapterNumber: 'unassigned',
      points: unassignedPoints,
      pointCount: unassignedPoints.length,
      questionCount: countUniqueQuestions(unassignedPoints)
    })
  }

  return {
    id: currentSubject,
    name: currentSubjectInfo?.name || currentSubject,
    chapters
  }
}

export function filterSpecialPracticeTree(tree, keyword) {
  if (!tree) return null

  const query = String(keyword || '').trim().toLowerCase()
  if (!query) return tree

  const chapters = tree.chapters
    .map((chapter) => {
      const points = chapter.points.filter((point) => {
        return (
          point.name.toLowerCase().includes(query) ||
          point.displayLabel?.toLowerCase().includes(query) ||
          point.pointId.toLowerCase().includes(query) ||
          chapter.name.toLowerCase().includes(query) ||
          String(chapter.displayName || '').toLowerCase().includes(query) ||
          String(chapter.focus || '').toLowerCase().includes(query) ||
          tree.name.toLowerCase().includes(query)
        )
      })

      if (points.length === 0) return null
      return {
        ...chapter,
        points,
        pointCount: points.length,
        questionCount: countUniqueQuestions(points)
      }
    })
    .filter(Boolean)

  return { ...tree, chapters }
}

export function buildChapterQuestionIdMap(tree) {
  const map = {}
  if (!tree) return map
  tree.chapters.forEach((chapter) => {
    map[chapter.id] = chapter.points.flatMap((point) => point.questionIds)
  })
  return map
}

export function buildGroupedSelectedQuestions(orderedSelectedQuestions) {
  const questionsByGroup = orderedSelectedQuestions.reduce((map, question) => {
    const groupKey = getSpecialPracticeGroup(question.type)
    if (!map[groupKey]) {
      map[groupKey] = []
    }
    map[groupKey].push(question)
    return map
  }, {})

  return ['choice', 'subjective']
    .map((groupKey) => ({
      key: groupKey,
      label: getQuestionTypeLabel(groupKey),
      description:
        groupKey === 'choice'
          ? '先快刷客观题，快速建立这一组知识点的答题感觉。'
          : '后做主观题，更适合集中复盘推导、论述和综合表达。',
      questions: questionsByGroup[groupKey] || []
    }))
    .filter((group) => group.questions.length > 0)
    .map((group) => ({
      ...group,
      rangeLabel: buildQuestionRangeLabel(group.questions)
    }))
}

export function buildSpecialPracticeDrawerEntries(orderedSelectedQuestions) {
  return orderedSelectedQuestions.map((question) => ({
    questionUid: question.questionUid,
    id: question.id,
    year: question.year
  }))
}

export function buildSpecialPracticePointStats(tree, questionMap) {
  const statusWeight = { correct: 100, answered: 55, wrong: 20, unanswered: 0 }
  const map = {}
  if (!tree) return map

  tree.chapters.forEach((chapter) => {
    chapter.points.forEach((point) => {
      const related = point.questionIds.map((key) => questionMap.get(key)).filter(Boolean)

      const total = related.length
      const done = related.filter((question) => question.isDone).length
      const progress = total === 0 ? 0 : Math.round((done / total) * 100)

      const scoreSum = related.reduce((sum, question) => {
        const normalized = normalizeQuestionStatus(question.status)
        return sum + (statusWeight[normalized] ?? 0)
      }, 0)
      const accuracy = total === 0 ? 0 : Math.round(scoreSum / total)

      map[point.id] = { total, done, progress, accuracy }
    })
  })

  return map
}

export function formatSpecialPracticePointProgress(stat) {
  if (!stat) return '0 题'
  if (stat.total === 0) return '讲解待配题'
  return `${stat.done}/${stat.total}`
}
