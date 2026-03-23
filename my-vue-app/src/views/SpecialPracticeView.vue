<script setup>
/**
 * SpecialPracticeView
 * 专项刷题视图，负责知识点目录筛选与题目矩阵联动。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import KnowledgeGuidePanel from '../components/special-practice/KnowledgeGuidePanel.vue'
import { getSyllabusPointName, getSyllabusTreeBySubject } from '../data/questionBank/syllabus'
import { getQuestionStatusToneClass, normalizeQuestionStatus } from '../utils/questionStatus'

const props = defineProps({
  subjectConfig: {
    type: Array,
    required: true
  },
  questions: {
    type: Array,
    required: true
  },
  selectedQuestionUid: {
    type: String,
    default: ''
  },
  activeQuestionYear: {
    type: Number,
    default: null
  },
  emptyText: {
    type: String,
    default: '暂无题目数据。'
  }
})

const emit = defineEmits(['select', 'sync-drawer-list'])

const currentSubject = ref(props.subjectConfig[0]?.key || 'ds')
const selectedChapterId = ref('all')
const selectedPointId = ref('all')
const keyword = ref('')
const expandedChapterMap = ref({})
const manualExpandedChapterMap = ref({})
const contentMode = ref('guide')
const motionDirection = ref('right')
const isMobileLayout = ref(false)
const isSidebarOpen = ref(false)

const subjectQuestions = computed(() => {
  return props.questions.filter((question) => question.subject === currentSubject.value)
})

const subjectNameMap = {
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
  const ownSubjectPointIds = ownSubjectPrefix
    ? pointIds.filter((pointId) => pointId.startsWith(ownSubjectPrefix))
    : []

  if (ownSubjectPointIds.length > 0) {
    return ownSubjectPointIds
  }

  return pointIds
}

function countUniqueQuestions(points) {
  return new Set(points.flatMap((point) => point.questionIds)).size
}

const currentTree = computed(() => {
  const currentSubjectInfo = props.subjectConfig.find((subject) => subject.key === currentSubject.value)
  const syllabusTree = getSyllabusTreeBySubject(subjectNameMap[currentSubject.value] || '')

  const grouped = subjectQuestions.value.reduce((map, question) => {
    const points = getSpecialPracticePointIds(question, currentSubject.value)
    points.forEach((pointId) => {
      if (!map[pointId]) map[pointId] = []
      map[pointId].push(question.key)
    })
    return map
  }, {})

  const usedPointIds = new Set()
  const chapters = syllabusTree.chapters
    .map((chapter) => {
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

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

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

function pointProgressText(pointId) {
  const stat = pointStats.value[pointId]
  if (!stat) return '0 题'
  if (stat.total === 0) return '讲解待配题'
  return `${stat.done}/${stat.total}`
}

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
        .map((key) => props.questions.find((question) => question.key === key))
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

const panelTransitionName = computed(() => {
  return motionDirection.value === 'left' ? 'panel-slide-left' : 'panel-slide-right'
})

function levelClass(accuracy) {
  if (accuracy >= 80) return 'good'
  if (accuracy >= 50) return 'mid'
  return 'low'
}

function pickSubject(subjectKey) {
  const currentIndex = props.subjectConfig.findIndex((subject) => subject.key === currentSubject.value)
  const nextIndex = props.subjectConfig.findIndex((subject) => subject.key === subjectKey)
  motionDirection.value = nextIndex < currentIndex ? 'left' : 'right'
  currentSubject.value = subjectKey
  selectedChapterId.value = 'all'
  selectedPointId.value = 'all'
  keyword.value = ''
  manualExpandedChapterMap.value = {}
  expandedChapterMap.value = {}
  contentMode.value = 'guide'
  isSidebarOpen.value = false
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
  motionDirection.value = 'right'
  selectedChapterId.value = chapterId
  selectedPointId.value = 'all'
  contentMode.value = 'guide'
  if (isMobileLayout.value) {
    isSidebarOpen.value = false
  }
}

function choosePoint(chapterId, pointId) {
  motionDirection.value = 'right'
  selectedChapterId.value = chapterId
  selectedPointId.value = pointId
  contentMode.value = 'guide'
  if (isMobileLayout.value) {
    isSidebarOpen.value = false
  }
}

function openSidebarDrawer() {
  isSidebarOpen.value = true
}

function closeSidebarDrawer() {
  isSidebarOpen.value = false
}

function applyResponsiveLayout() {
  isMobileLayout.value = window.innerWidth < 1024
  if (!isMobileLayout.value) {
    isSidebarOpen.value = false
  }
}

function showGuide() {
  contentMode.value = 'guide'
}

function showPractice() {
  contentMode.value = 'practice'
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
    emit('sync-drawer-list', entries)
  },
  { immediate: true }
)

onMounted(() => {
  applyResponsiveLayout()
  window.addEventListener('resize', applyResponsiveLayout)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', applyResponsiveLayout)
})
</script>

<template>
  <section class="special-layout">
    <div class="subject-switcher">
      <button
        v-for="subject in subjectConfig"
        :key="subject.key"
        class="subject-chip"
        :class="[subject.tone, { active: currentSubject === subject.key }]"
        @click="pickSubject(subject.key)"
      >
        <span class="icon">{{ subject.icon }}</span>
        <span>{{ subject.name }}</span>
      </button>
    </div>

    <div class="content-layout">
      <div v-if="isMobileLayout && isSidebarOpen" class="sidebar-mask" @click="closeSidebarDrawer"></div>

      <aside :class="['sidebar', `subject-${currentSubject}`, { mobile: isMobileLayout, open: isSidebarOpen }]">
        <div v-if="isMobileLayout" class="sidebar-mobile-head">
          <strong>知识点目录</strong>
          <button type="button" class="sidebar-close" @click="closeSidebarDrawer">关闭</button>
        </div>

        <div class="sidebar-content">
          <div class="search-wrap">
            <span class="search-icon" aria-hidden="true">
              <svg viewBox="0 0 16 16">
                <circle cx="7" cy="7" r="4.5" />
                <path d="M10.5 10.5L14 14" />
              </svg>
            </span>
            <input v-model="keyword" type="text" placeholder="搜索章节 / 考点 / 编码" />
            <button v-if="keyword.trim()" type="button" class="clear-btn" aria-label="清空搜索" @click="clearKeyword">×</button>
          </div>

          <button class="all-point" :class="{ active: selectedChapterId === 'all' }" @click="chooseChapter('all')">
            全部考点
          </button>

          <div v-if="filteredTree" class="tree-root">
            <div v-for="chapter in filteredTree.chapters" :key="chapter.id" class="chapter-node">
              <div
                class="chapter-row"
                :class="{
                  active: selectedChapterId === chapter.id && selectedPointId === 'all',
                  'path-active': selectedChapterId === chapter.id
                }"
              >
                <button type="button" class="chapter-main" @click="chooseChapter(chapter.id)">
                  <span class="chapter-copy">
                    <span class="chapter-name" v-html="highlightKeyword(chapter.displayName || chapter.name)"></span>
                    <small class="chapter-meta">
                      {{ chapter.questionCount }} 题 · {{ chapter.pointCount }} 个考点<span v-if="chapter.focus"> · {{ chapter.focus }}</span>
                    </small>
                  </span>
                </button>
                <button type="button" class="chapter-toggle" @click="toggleChapter(chapter.id)">{{ expandedChapterMap[chapter.id] ? '▾' : '▸' }}</button>
              </div>

              <Transition name="tree-fade">
                <ul v-show="expandedChapterMap[chapter.id]" class="point-list">
                  <li v-for="point in chapter.points" :key="point.id">
                    <button
                      type="button"
                      class="point-item"
                      :class="{ active: selectedPointId === point.id, 'empty-node': (pointStats[point.id]?.total || 0) === 0 }"
                      @click="choosePoint(chapter.id, point.id)"
                    >
                      <div class="point-title">
                        <span class="point-name" v-html="highlightKeyword(point.name)"></span>
                        <small class="point-code">{{ point.pointId }}</small>
                      </div>
                      <div class="point-meta">
                        <small class="point-progress">{{ pointProgressText(point.id) }}</small>
                      </div>
                      <div class="mini-bar">
                        <span :style="{ width: `${pointStats[point.id]?.progress || 0}%` }"></span>
                      </div>
                      <span class="start-hint" aria-hidden="true">
                        <svg viewBox="0 0 16 16">
                          <path d="M6 3l5 5-5 5" />
                        </svg>
                      </span>
                    </button>
                  </li>
                </ul>
              </Transition>
            </div>
          </div>
        </div>
      </aside>

      <section :class="['main-content', `subject-${currentSubject}`]">
        <header class="matrix-head">
          <div class="matrix-head-left">
            <button v-if="isMobileLayout" type="button" class="catalog-btn" @click="openSidebarDrawer">目录</button>
            <h3>{{ currentPanelTitle }}</h3>
          </div>
          <div class="matrix-head-right">
            <div class="content-mode-switch">
              <button type="button" :class="{ active: contentMode === 'guide' }" @click="showGuide">知识点讲解</button>
              <button type="button" :class="{ active: contentMode === 'practice' }" @click="showPractice">练题矩阵</button>
            </div>
          </div>
        </header>

        <div class="matrix-scroll">
          <Transition :name="panelTransitionName" mode="out-in">
            <KnowledgeGuidePanel
              v-if="contentMode === 'guide'"
              :key="`guide-${currentSubject}-${selectedChapterId}-${selectedPointId}`"
              :subject-name="subjectNameMap[currentSubject] || currentSubject"
              :chapters="guideChapters"
              :chapter="selectedChapter"
              :point="selectedPoint"
              :related-questions="selectedQuestions"
              @open-practice="showPractice"
              @pick-chapter="chooseChapter"
              @pick-point="(pointId) => choosePoint(selectedChapter?.id || 'all', pointId)"
            />

            <div v-else-if="selectedQuestions.length > 0" :key="`${currentSubject}-${selectedChapterId}-${selectedPointId}`" class="q-grid">
              <div
                v-for="typeGroup in groupedSelectedQuestions"
                :key="typeGroup.key"
                class="type-group"
              >
                <div class="type-split">
                  <div class="type-split-copy">
                    <span class="type-label">
                      {{ typeGroup.rangeLabel ? `${typeGroup.label}（${typeGroup.rangeLabel}）` : typeGroup.label }}
                    </span>
                    <small>{{ typeGroup.description }}</small>
                  </div>
                  <span class="type-count">{{ typeGroup.questions.length }} 题</span>
                </div>
                <button
                  v-for="question in typeGroup.questions"
                  :key="question.key"
                  class="q-cell"
                  :class="[
                    getQuestionStatusToneClass(question.status, 'tone'),
                    { chosen: selectedQuestionUid === question.questionUid && activeQuestionYear === question.year },
                    Number(question.year) >= 2020 ? 'era-recent' : 'era-old'
                  ]"
                  :title="`${question.year}年真题 · 第 ${question.id} 题`"
                  @click="emit('select', { ...question, mode: 'practice', sourceWorkspace: 'practice' })"
                >
                  <small class="q-year">{{ String(question.year).slice(-2) }}</small>
                  <strong class="q-id">{{ question.id }}</strong>
                </button>
              </div>
            </div>
            <div v-else key="empty" class="empty-tip">{{ emptyText }}</div>
          </Transition>
        </div>
      </section>
    </div>
  </section>
</template>

<style scoped>
.special-layout {
  display: grid;
  gap: 1rem;
}

.subject-switcher {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.65rem;
}

.subject-chip {
  border: none;
  border-radius: 999px;
  background: rgba(248, 250, 252, 0.88);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.42rem;
  padding: 0.62rem 0.72rem;
  font-size: 0.86rem;
  color: #334155;
  cursor: pointer;
  transition: all 0.2s ease;
}

.subject-chip .icon {
  width: 1.3rem;
  height: 1.3rem;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.subject-chip.ds .icon {
  background: #e0e7ff;
}

.subject-chip.co .icon {
  background: #fce7f3;
}

.subject-chip.os .icon {
  background: #dcfce7;
}

.subject-chip.cn .icon {
  background: #ffedd5;
}

.subject-chip.active {
  background: #1d4ed8;
  color: #fff;
  box-shadow: 0 10px 24px rgba(29, 78, 216, 0.16);
}

.subject-chip:hover:not(.active) {
  background: #f1f5f9;
  color: #1e293b;
}

.content-layout {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr);
  gap: 0.75rem;
}

.sidebar,
.main-content {
  border: none;
  min-width: 0;
}

.main-content {
  --year-accent: #2563eb;
  display: flex;
  flex-direction: column;
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.98) 100%);
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.05);
}

.main-content.subject-ds {
  --year-accent: #2563eb;
}

.main-content.subject-co {
  --year-accent: #14b8a6;
}

.main-content.subject-os {
  --year-accent: #f97316;
}

.main-content.subject-cn {
  --year-accent: #8b5cf6;
}

.sidebar {
  padding: 0.88rem;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.82);
  box-shadow: 0 14px 34px rgba(15, 23, 42, 0.04);
  max-height: calc(100vh - 190px);
  max-height: calc(100dvh - 190px);
  overflow: auto;
}

.sidebar-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.32);
  z-index: 38;
}

.sidebar-mobile-head {
  display: none;
}

.sidebar-close {
  border: none;
  border-radius: 999px;
  background: #f1f5f9;
  color: #475569;
  font-size: 0.8rem;
  font-weight: 600;
  min-height: 2rem;
  padding: 0.26rem 0.7rem;
  line-height: 1;
  cursor: pointer;
}

.sidebar-content {
  min-height: 1px;
}

.search-wrap input {
  width: 100%;
  border: none;
  border-radius: 14px;
  background: #f8fafc;
  padding: 0.45rem 1.7rem 0.45rem 1.6rem;
  font-size: 0.84rem;
  color: #334155;
}

.search-wrap input:focus {
  outline: none;
  background: #f1f5f9;
}

.search-wrap {
  position: relative;
}

.search-icon {
  position: absolute;
  left: 0.52rem;
  top: 50%;
  transform: translateY(-50%);
  color: #94a3b8;
  pointer-events: none;
  display: inline-flex;
}

.search-icon svg {
  width: 0.78rem;
  height: 0.78rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.6;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.clear-btn {
  position: absolute;
  right: 0.34rem;
  top: 50%;
  transform: translateY(-50%);
  border: none;
  background: transparent;
  color: #94a3b8;
  width: 1.2rem;
  height: 1.2rem;
  border-radius: 999px;
  font-size: 0.88rem;
  line-height: 1;
  cursor: pointer;
  transition: all 0.18s ease;
}

.clear-btn:hover {
  color: #2563eb;
  background: #eff6ff;
}

:deep(.match-highlight) {
  color: #2563eb;
  font-weight: 600;
}

.all-point {
  margin-top: 0.55rem;
  width: 100%;
  border: none;
  border-radius: 14px;
  background: transparent;
  padding: 0.62rem 0.86rem;
  text-align: left;
  font-size: 0.84rem;
  color: #334155;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.all-point:hover {
  background: #f3f4f6;
}

.all-point.active {
  background: rgba(239, 246, 255, 0.82);
  color: #1d4ed8;
}

.tree-root {
  margin-top: 0.55rem;
  display: grid;
  gap: 0.52rem;
}

.chapter-node {
  display: grid;
  gap: 0.18rem;
}

.chapter-row {
  margin-left: 0;
  border: none;
  border-radius: 14px;
  background: transparent;
  display: flex;
  align-items: center;
  transition: all 0.2s ease;
}

.chapter-row:hover {
  background: #f3f4f6;
}

.chapter-row.active {
  background: rgba(239, 246, 255, 0.82);
}

.chapter-row.path-active {
  background: rgba(248, 250, 252, 0.88);
}

.chapter-row.active .chapter-name,
.chapter-row.path-active .chapter-name {
  color: #1d4ed8;
}

.chapter-main,
.chapter-toggle {
  border: none;
  background: transparent;
  color: #334155;
  cursor: pointer;
}

.chapter-main {
  flex: 1;
  text-align: left;
  padding: 0.62rem 0.82rem;
  font-size: 0.82rem;
}

.chapter-copy {
  display: grid;
  gap: 0.08rem;
}

.chapter-name {
  font-weight: 700;
}

.chapter-meta {
  color: #94a3b8;
  font-size: 0.68rem;
  line-height: 1.45;
}

.chapter-toggle {
  padding: 0.34rem 0.5rem;
  font-size: 0.78rem;
}

.point-list {
  list-style: none;
  margin: 0.34rem 0 0 1.2rem;
  padding: 0;
  display: grid;
  gap: 0.22rem;
}

.point-item {
  width: 100%;
  border: none;
  border-radius: 14px;
  background: transparent;
  padding: 0.62rem 0.86rem 0.78rem 1rem;
  text-align: left;
  cursor: pointer;
  position: relative;
  transition: all 0.2s ease;
}

.point-item.active {
  background: rgba(239, 246, 255, 0.84);
}

.point-item.active:hover {
  background: rgba(239, 246, 255, 0.92);
}

.point-item:hover {
  background: #f3f4f6;
}

.point-item.empty-node {
  background: transparent;
}

.point-item.empty-node .point-name,
.point-item.empty-node .point-code,
.point-item.empty-node .point-progress {
  color: #94a3b8;
}

.point-title {
  display: flex;
  justify-content: flex-start;
  align-items: center;
  gap: 0.38rem;
  font-size: 0.72rem;
  color: #334155;
}

.point-name {
  font-weight: 600;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.point-code {
  font-size: 0.58rem;
  color: #a8b3c4;
  font-weight: 400;
  letter-spacing: 0.01em;
}

.point-meta {
  margin-top: 0.18rem;
  display: flex;
  justify-content: flex-start;
  font-size: 0.66rem;
  color: #97a3b6;
}

.point-progress {
  font-size: 0.64rem;
  color: #9aa7ba;
}

.mini-bar {
  position: absolute;
  left: 1rem;
  right: 0.7rem;
  bottom: 0.28rem;
  height: 2px;
  background: rgba(226, 232, 240, 0.95);
  border-radius: 999px;
  overflow: hidden;
}

.mini-bar span {
  display: block;
  height: 100%;
  background: #2563eb;
}

.sidebar.subject-ds .mini-bar span { background: #2563eb; }
.sidebar.subject-co .mini-bar span { background: #14b8a6; }
.sidebar.subject-os .mini-bar span { background: #f97316; }
.sidebar.subject-cn .mini-bar span { background: #8b5cf6; }

.start-hint {
  position: absolute;
  right: 0.52rem;
  top: 50%;
  transform: translateY(-50%) translateX(-4px);
  display: inline-flex;
  align-items: center;
  color: rgba(37, 99, 235, 0.65);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.start-hint svg {
  width: 0.72rem;
  height: 0.72rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.9;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.point-item:hover .start-hint {
  opacity: 0.95;
  transform: translateY(-50%) translateX(0);
}

.matrix-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid #f1f5f9;
  padding: 1rem 1.2rem 0.8rem;
}

.matrix-head-left {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  min-width: 0;
}

.catalog-btn {
  border: none;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  font-size: 0.8rem;
  font-weight: 600;
  min-height: 2rem;
  padding: 0.28rem 0.72rem;
  line-height: 1;
  cursor: pointer;
  flex-shrink: 0;
}

.matrix-head h3 {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 700;
  line-height: 1.15;
  color: #0f172a;
}

.matrix-head span {
  color: #64748b;
  font-size: 0.8rem;
}

.matrix-head-right {
  display: inline-flex;
  align-items: center;
  gap: 0.7rem;
}

.content-mode-switch {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.2rem;
  padding: 0.22rem;
  border: none;
  border-radius: 999px;
  background: #f1f5f9;
  max-width: 100%;
}

.content-mode-switch button {
  border: none;
  background: transparent;
  color: #64748b;
  border-radius: 999px;
  font-size: 0.76rem;
  font-weight: 600;
  padding: 0.34rem 0.68rem;
  cursor: pointer;
  transition: all 0.18s ease;
  white-space: nowrap;
}

.content-mode-switch button.active {
  background: #ffffff;
  color: #2563eb;
  box-shadow: 0 10px 22px rgba(15, 23, 42, 0.06);
}

.matrix-scroll {
  padding: 1rem 1.15rem 1.15rem;
  max-height: calc(100vh - 260px);
  max-height: calc(100dvh - 260px);
  overflow: auto;
}

.sidebar,
.matrix-scroll {
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.72) transparent;
  scrollbar-gutter: stable;
}

.sidebar::-webkit-scrollbar,
.matrix-scroll::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

.sidebar::-webkit-scrollbar-track,
.matrix-scroll::-webkit-scrollbar-track {
  background: transparent;
}

.sidebar::-webkit-scrollbar-thumb,
.matrix-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(203, 213, 225, 0.95);
}

.sidebar::-webkit-scrollbar-thumb:hover,
.matrix-scroll::-webkit-scrollbar-thumb:hover {
  background: rgba(148, 163, 184, 0.92);
}

.q-grid {
  display: grid;
  gap: 0.62rem;
  width: 100%;
  max-width: 1080px;
  margin: 0 auto;
}

.type-group {
  display: grid;
  grid-template-columns: repeat(10, minmax(0, 1fr));
  gap: 0.46rem;
  padding-top: 0.2rem;
}

.type-split {
  position: sticky;
  top: 0;
  z-index: 6;
  grid-column: 1 / -1;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.6rem;
  padding: 0.68rem 0.82rem;
  background: rgba(248, 250, 252, 0.96);
  backdrop-filter: blur(3px);
  border: none;
  border-radius: 20px;
}

.type-split::before {
  content: '';
  position: absolute;
  left: 0.42rem;
  top: 0.5rem;
  bottom: 0.5rem;
  width: 4px;
  border-radius: 999px;
  background: #2563eb;
}

.type-split-copy {
  display: grid;
  gap: 0.14rem;
  padding-left: 0.62rem;
}

.type-label {
  letter-spacing: 0.01em;
  color: #334155;
  font-size: 0.82rem;
  font-weight: 700;
}

.type-split-copy small {
  color: #94a3b8;
  font-size: 0.7rem;
  line-height: 1.5;
}

.type-count {
  flex-shrink: 0;
  color: #64748b;
  font-size: 0.78rem;
  font-weight: 700;
  padding-top: 0.06rem;
}

.q-cell {
  aspect-ratio: 1 / 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.08rem;
  border-radius: 12px;
  border: none;
  color: #334155;
  background: #f8fafc;
  cursor: pointer;
  transition: all 0.2s ease;
}

.q-year {
  font-size: 12px;
  line-height: 1;
  color: #94a3b8;
  font-weight: 500;
}

.q-id {
  font-size: 1.02rem;
  line-height: 1;
  font-weight: 600;
  color: #334155;
}

.q-cell.era-old {
  background: #f8fafc;
}

.q-cell.era-recent {
  background: #eef2f7;
}

.q-cell:hover {
  transform: translateY(-2px);
  background: #ffffff;
  box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1);
}

.q-cell.chosen {
  background: #ffffff;
  box-shadow:
    0 0 0 2px rgba(59, 130, 246, 0.18),
    0 8px 18px rgba(37, 99, 235, 0.12);
}

.q-cell.tone-unanswered,
.q-cell.tone-answered { background: #eef2f7; }
.q-cell.tone-correct { background: #dcfce7; color: #166534; }
.q-cell.tone-wrong { background: #fee2e2; color: #991b1b; }

.empty-tip {
  padding: 0.9rem;
  color: #64748b;
  font-size: 0.85rem;
}

.tree-fade-enter-active,
.tree-fade-leave-active,
.panel-slide-left-enter-active,
.panel-slide-left-leave-active,
.panel-slide-right-enter-active,
.panel-slide-right-leave-active {
  transition: opacity 0.3s ease, transform 0.3s ease;
}

.tree-fade-enter-from,
.tree-fade-leave-to,
.panel-slide-left-enter-from,
.panel-slide-left-leave-to,
.panel-slide-right-enter-from,
.panel-slide-right-leave-to {
  opacity: 0;
}

.panel-slide-right-enter-from,
.panel-slide-left-leave-to {
  transform: translateX(12px);
}

.panel-slide-left-enter-from,
.panel-slide-right-leave-to {
  transform: translateX(-12px);
}

@media (max-width: 1000px) {
  .subject-switcher {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .type-group {
    grid-template-columns: repeat(8, minmax(0, 1fr));
  }
}

@media (max-width: 1023px) {
  .content-layout {
    grid-template-columns: 1fr;
  }

  .main-content {
    width: 100%;
  }

  .sidebar {
    max-height: none;
  }

  .sidebar.mobile {
    position: fixed;
    top: 0;
    left: 0;
    bottom: 0;
    height: 100vh;
    height: 100dvh;
    width: min(86vw, 340px);
    padding: 0.62rem;
    border-radius: 0 24px 24px 0;
    border-left: none;
    z-index: 40;
    transform: translateX(-108%);
    transition: transform 0.28s ease;
    box-shadow: 12px 0 28px rgba(15, 23, 42, 0.16);
  }

  .sidebar.mobile.open {
    transform: translateX(0);
  }

  .sidebar-mobile-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 0.5rem;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid #f1f5f9;
  }

  .catalog-btn,
  .sidebar-close {
    min-height: 2.25rem;
    padding: 0.38rem 0.82rem;
  }

  .matrix-scroll {
    max-height: calc(100vh - 240px);
    max-height: calc(100dvh - 240px);
  }
}

@media (max-width: 560px) {
  .matrix-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 0.6rem;
  }

  .matrix-head-left {
    width: 100%;
    justify-content: space-between;
  }

  .matrix-head-right {
    width: 100%;
    flex-direction: column;
    align-items: flex-start;
  }

  .content-mode-switch {
    width: 100%;
  }

  .content-mode-switch button {
    flex: 1;
    text-align: center;
  }

  .type-group {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }

  .type-split {
    flex-direction: column;
  }
}

@media (max-width: 420px) {
  .matrix-head {
    padding: 0.8rem 0.88rem 0.72rem;
  }

  .matrix-head h3 {
    font-size: 1.05rem;
  }

  .catalog-btn,
  .sidebar-close {
    min-height: 2.4rem;
    border-radius: 11px;
    font-size: 0.82rem;
    padding: 0.42rem 0.88rem;
  }

  .content-mode-switch {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.25rem;
    border-radius: 12px;
  }

  .content-mode-switch button {
    width: 100%;
    padding: 0.42rem 0.38rem;
    font-size: 0.74rem;
  }

  .matrix-scroll {
    padding: 0.65rem;
  }

  .type-group {
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.4rem;
  }

  .type-split {
    padding: 0.48rem 0.55rem;
  }

  .type-split-copy {
    padding-left: 0.56rem;
  }

  .type-split-copy small {
    font-size: 0.68rem;
  }

  .q-year {
    font-size: 0.56rem;
  }

  .q-id {
    font-size: 0.88rem;
  }
}

@media (max-width: 360px) {
  .type-group {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
</style>
