import { computed, ref, unref, watch } from 'vue'
import { getSyllabusPointName, getSyllabusTreeBySubject } from '../data/questionBank/syllabus'
import { normalizeQuestionStatus } from '../utils/questionStatus'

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

function getSpecialPracticePointIds(question, subjectKey) {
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

function countUniqueQuestions(points) {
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

function compareQuestionOrder(a, b) {
  const typeRankA = a.type === 'choice' ? 0 : 1
  const typeRankB = b.type === 'choice' ? 0 : 1
  if (typeRankA !== typeRankB) return typeRankA - typeRankB

  const yearDiff = Number(a.year || 0) - Number(b.year || 0)
  if (yearDiff !== 0) return yearDiff

  return Number(a.id || 0) - Number(b.id || 0)
}

function buildQuestionRangeLabel(questions) {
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

export function useSpecialPracticeTree({ subjectConfig, questions, onSyncDrawerList } = {}) {
  const currentSubject = ref(unref(subjectConfig)?.[0]?.key || 'ds')
  const selectedChapterId = ref('all')
  const selectedPointId = ref('all')
  const keyword = ref('')
  const expandedChapterMap = ref({})
  const manualExpandedChapterMap = ref({})

  const subjectQuestions = computed(() => {
    return (unref(questions) || []).filter((question) => question.subject === currentSubject.value)
  })

  const currentTree = computed(() => {
    const currentSubjectInfo = (unref(subjectConfig) || []).find((subject) => subject.key === currentSubject.value)
    const syllabusTree = getSyllabusTreeBySubject(specialPracticeSubjectNameMap[currentSubject.value] || '')

    const grouped = subjectQuestions.value.reduce((map, question) => {
      const points = getSpecialPracticePointIds(question, currentSubject.value)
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
        id: `${currentSubject.value}-chapter-cross`,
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
        id: `${currentSubject.value}-chapter-unassigned`,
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
      id: currentSubject.value,
      name: currentSubjectInfo?.name || currentSubject.value,
      chapters
    }
  })

  const chapterQuestionIdMap = computed(() => {
    const map = {}
    if (!currentTree.value) return map
    currentTree.value.chapters.forEach((chapter) => {
      map[chapter.id] = chapter.points.flatMap((point) => point.questionIds)
    })
    return map
  })

  const filteredTree = computed(() => {
    if (!currentTree.value) return null

    const query = keyword.value.trim().toLowerCase()
    if (!query) return currentTree.value

    const chapters = currentTree.value.chapters
      .map((chapter) => {
        const points = chapter.points.filter((point) => {
          return (
            point.name.toLowerCase().includes(query) ||
            point.displayLabel?.toLowerCase().includes(query) ||
            point.pointId.toLowerCase().includes(query) ||
            chapter.name.toLowerCase().includes(query) ||
            String(chapter.displayName || '').toLowerCase().includes(query) ||
            String(chapter.focus || '').toLowerCase().includes(query) ||
            currentTree.value.name.toLowerCase().includes(query)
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

    return { ...currentTree.value, chapters }
  })

  function highlightKeyword(text) {
    const source = String(text || '')
    const query = keyword.value.trim()
    const safeSource = escapeHtml(source)
    if (!query) return safeSource

    const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    const pattern = new RegExp(escapedQuery, 'gi')
    return safeSource.replace(pattern, (match) => `<span class="match-highlight">${match}</span>`)
  }

  function clearKeyword() {
    keyword.value = ''
  }

  const selectedChapter = computed(() => {
    if (!filteredTree.value || selectedChapterId.value === 'all') return null
    return filteredTree.value.chapters.find((chapter) => chapter.id === selectedChapterId.value) || null
  })

  const selectedPoint = computed(() => {
    if (!selectedChapter.value || selectedPointId.value === 'all') return null
    return selectedChapter.value.points.find((point) => point.id === selectedPointId.value) || null
  })

  const selectedQuestions = computed(() => {
    let pool = subjectQuestions.value

    if (selectedChapterId.value !== 'all') {
      const chapterKeys = new Set(chapterQuestionIdMap.value[selectedChapterId.value] || [])
      pool = pool.filter((question) => chapterKeys.has(question.key))
    }

    if (selectedPoint.value) {
      const pointKeys = new Set(selectedPoint.value.questionIds)
      pool = pool.filter((question) => pointKeys.has(question.key))
    }

    return pool
  })

  const guideChapters = computed(() => filteredTree.value?.chapters || [])

  const currentPanelTitle = computed(() => {
    if (selectedPoint.value?.name) return selectedPoint.value.name
    if (selectedChapter.value) return `${selectedChapter.value.shortName || selectedChapter.value.name} · 全部考点`
    return '全部考点'
  })

  const orderedSelectedQuestions = computed(() => {
    return selectedQuestions.value.slice().sort(compareQuestionOrder)
  })

  const groupedSelectedQuestions = computed(() => {
    const groups = [
      {
        key: 'choice',
        label: '选择题',
        description: '先快刷客观题，快速建立这一组知识点的答题感觉。',
        questions: orderedSelectedQuestions.value.filter((question) => question.type === 'choice')
      },
      {
        key: 'subjective',
        label: '主观题',
        description: '后做主观题，更适合集中复盘推导、论述和综合表达。',
        questions: orderedSelectedQuestions.value.filter((question) => question.type === 'subjective')
      }
    ]

    return groups
      .filter((group) => group.questions.length > 0)
      .map((group) => ({
        ...group,
        rangeLabel: buildQuestionRangeLabel(group.questions)
      }))
  })

  const drawerEntries = computed(() => {
    return orderedSelectedQuestions.value.map((question) => ({
      questionUid: question.questionUid,
      id: question.id,
      year: question.year
    }))
  })

  const pointStats = computed(() => {
    const statusWeight = { correct: 100, answered: 55, wrong: 20, unanswered: 0 }
    const map = {}
    if (!filteredTree.value) return map

    filteredTree.value.chapters.forEach((chapter) => {
      chapter.points.forEach((point) => {
        const related = point.questionIds
          .map((key) => (unref(questions) || []).find((question) => question.key === key))
          .filter(Boolean)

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
  })

  function pointProgressText(pointId) {
    const stat = pointStats.value[pointId]
    if (!stat) return '0 题'
    if (stat.total === 0) return '讲解待配题'
    return `${stat.done}/${stat.total}`
  }

  function pickSubject(subjectKey) {
    currentSubject.value = subjectKey
    selectedChapterId.value = 'all'
    selectedPointId.value = 'all'
    keyword.value = ''
    manualExpandedChapterMap.value = {}
    expandedChapterMap.value = {}
  }

  function toggleChapter(chapterId) {
    const nextValue = !(manualExpandedChapterMap.value[chapterId] ?? expandedChapterMap.value[chapterId] ?? true)
    manualExpandedChapterMap.value = {
      ...manualExpandedChapterMap.value,
      [chapterId]: nextValue
    }
    expandedChapterMap.value = {
      ...expandedChapterMap.value,
      [chapterId]: nextValue
    }
  }

  function chooseChapter(chapterId) {
    selectedChapterId.value = chapterId
    selectedPointId.value = 'all'
  }

  function choosePoint(chapterId, pointId) {
    selectedChapterId.value = chapterId
    selectedPointId.value = pointId
  }

  function syncExpandedChapterState(tree) {
    if (!tree) return

    const queryActive = Boolean(keyword.value.trim())
    const nextManual = { ...manualExpandedChapterMap.value }
    const nextExpanded = { ...expandedChapterMap.value }

    tree.chapters.forEach((chapter) => {
      if (!(chapter.id in nextManual)) {
        nextManual[chapter.id] = false
      }
      nextExpanded[chapter.id] = queryActive ? true : nextManual[chapter.id]
    })

    manualExpandedChapterMap.value = nextManual
    expandedChapterMap.value = nextExpanded
  }

  watch(
    filteredTree,
    (tree) => {
      syncExpandedChapterState(tree)
    },
    { immediate: true }
  )

  watch(
    drawerEntries,
    (entries) => {
      onSyncDrawerList?.(entries)
    },
    { immediate: true }
  )

  return {
    currentSubject,
    selectedChapterId,
    selectedPointId,
    keyword,
    expandedChapterMap,
    subjectNameMap: specialPracticeSubjectNameMap,
    filteredTree,
    selectedChapter,
    selectedPoint,
    selectedQuestions,
    guideChapters,
    currentPanelTitle,
    groupedSelectedQuestions,
    pointStats,
    highlightKeyword,
    clearKeyword,
    pointProgressText,
    pickSubject,
    toggleChapter,
    chooseChapter,
    choosePoint
  }
}
