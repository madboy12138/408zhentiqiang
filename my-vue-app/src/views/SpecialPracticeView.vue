<script setup>
/**
 * SpecialPracticeView
 * 专项刷题视图，负责知识点目录筛选与题目矩阵联动。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getOrderedPointEntriesBySubject, getSyllabusPointName } from '../data/questionBank/syllabus'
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
  selectedQuestionId: {
    type: Number,
    default: null
  },
  selectedYear: {
    type: Number,
    default: null
  },
  emptyText: {
    type: String,
    default: '暂无题目数据。'
  }
})

const emit = defineEmits(['select'])

const currentSubject = ref(props.subjectConfig[0]?.key || 'ds')
const selectedChapterId = ref('all')
const selectedPointId = ref('all')
const keyword = ref('')
const expandedChapterMap = ref({})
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

const currentTree = computed(() => {
  const currentSubjectInfo = props.subjectConfig.find((subject) => subject.key === currentSubject.value)
  const syllabusOrderedPoints = getOrderedPointEntriesBySubject(subjectNameMap[currentSubject.value] || '')
  const syllabusOrderMap = new Map(syllabusOrderedPoints.map((point) => [point.id, point.order]))

  const grouped = subjectQuestions.value.reduce((map, question) => {
    const points = question.pointIds?.length ? question.pointIds : ['UNASSIGNED']
    points.forEach((pointId) => {
      if (!map[pointId]) map[pointId] = []
      map[pointId].push(question.key)
    })
    return map
  }, {})

  const points = Object.entries(grouped)
    .sort((a, b) => {
      const orderA = syllabusOrderMap.has(a[0]) ? syllabusOrderMap.get(a[0]) : Number.MAX_SAFE_INTEGER
      const orderB = syllabusOrderMap.has(b[0]) ? syllabusOrderMap.get(b[0]) : Number.MAX_SAFE_INTEGER
      if (orderA !== orderB) return orderA - orderB
      return a[0].localeCompare(b[0], 'zh-Hans-CN')
    })
    .map(([pointId, questionIds]) => ({
      id: pointId,
      name: getSyllabusPointName(pointId),
      pointId,
      questionIds
    }))

  return {
    id: currentSubject.value,
    name: currentSubjectInfo?.name || currentSubject.value,
    chapters: [
      {
        id: `${currentSubject.value}-knowledge`,
        name: '知识点',
        points
      }
    ]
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
          chapter.name.toLowerCase().includes(query) ||
          currentTree.value.name.toLowerCase().includes(query)
        )
      })

      if (points.length === 0) return null
      return { ...chapter, points }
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

const groupedSelectedQuestions = computed(() => {
  const map = selectedQuestions.value.reduce((result, question) => {
    const year = Number(question.year) || 0
    if (!result[year]) result[year] = []
    result[year].push(question)
    return result
  }, {})

  return Object.entries(map)
    .map(([year, questions]) => ({
      year: Number(year),
      questions: questions.slice().sort((a, b) => a.id - b.id)
    }))
    .sort((a, b) => b.year - a.year)
})

const pointStats = computed(() => {
  const statusWeight = { learned: 100, fuzzy: 55, wrong: 20, unseen: 0 }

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
  isSidebarOpen.value = false
}

function toggleChapter(chapterId) {
  expandedChapterMap.value[chapterId] = !expandedChapterMap.value[chapterId]
}

function chooseChapter(chapterId) {
  motionDirection.value = 'right'
  selectedChapterId.value = chapterId
  selectedPointId.value = 'all'
  if (isMobileLayout.value) {
    isSidebarOpen.value = false
  }
}

function choosePoint(chapterId, pointId) {
  motionDirection.value = 'right'
  selectedChapterId.value = chapterId
  selectedPointId.value = pointId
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

watch(
  filteredTree,
  (tree) => {
    if (!tree) return
    const next = { ...expandedChapterMap.value }
    tree.chapters.forEach((chapter) => {
      if (!(chapter.id in next)) next[chapter.id] = true
    })
    expandedChapterMap.value = next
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
            <input v-model="keyword" type="text" placeholder="搜索章节/考点" />
            <button v-if="keyword.trim()" type="button" class="clear-btn" aria-label="清空搜索" @click="clearKeyword">×</button>
          </div>

          <button class="all-point" :class="{ active: selectedChapterId === 'all' }" @click="chooseChapter('all')">
            全部考点
          </button>

          <div v-if="filteredTree" class="tree-root">
            <div v-for="chapter in filteredTree.chapters" :key="chapter.id" class="chapter-node">
              <div class="chapter-row" :class="{ active: selectedChapterId === chapter.id && selectedPointId === 'all' }">
                <button class="chapter-main" @click="chooseChapter(chapter.id)"><span v-html="highlightKeyword(chapter.name)"></span></button>
                <button class="chapter-toggle" @click="toggleChapter(chapter.id)">{{ expandedChapterMap[chapter.id] ? '▾' : '▸' }}</button>
              </div>

              <Transition name="tree-fade">
                <ul v-show="expandedChapterMap[chapter.id]" class="point-list">
                  <li v-for="point in chapter.points" :key="point.id">
                    <button class="point-item" :class="{ active: selectedPointId === point.id }" @click="choosePoint(chapter.id, point.id)">
                      <div class="point-title">
                        <span class="point-name" v-html="highlightKeyword(point.name)"></span>
                        <small class="point-code">{{ point.pointId }}</small>
                      </div>
                      <div class="point-meta">
                        <small class="point-progress">{{ pointStats[point.id]?.done || 0 }}/{{ pointStats[point.id]?.total || 0 }}</small>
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
            <h3>{{ selectedPoint && selectedPoint.name ? selectedPoint.name : selectedChapter && selectedChapter.name ? `${selectedChapter.name} · 全部考点` : '全部考点' }}</h3>
          </div>
          <span>题目 {{ selectedQuestions.length }}</span>
        </header>

        <div class="matrix-scroll">
          <Transition :name="panelTransitionName" mode="out-in">
            <div v-if="selectedQuestions.length > 0" :key="`${currentSubject}-${selectedChapterId}-${selectedPointId}`" class="q-grid">
              <div
                v-for="yearGroup in groupedSelectedQuestions"
                :key="yearGroup.year"
                class="year-group"
              >
                <div class="year-split"><span class="year-label">{{ yearGroup.year }} 年</span></div>
                <button
                  v-for="question in yearGroup.questions"
                  :key="question.key"
                  class="q-cell"
                  :class="[
                    getQuestionStatusToneClass(question.status, 'tone'),
                    { chosen: selectedQuestionId === question.id && selectedYear === question.year },
                    Number(question.year) >= 2020 ? 'era-recent' : 'era-old'
                  ]"
                  :title="`${question.year}年真题 · 第 ${question.id} 题`"
                  @click="emit('select', { id: question.id, year: question.year })"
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
  gap: 0.75rem;
}

.subject-switcher {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.55rem;
}

.subject-chip {
  border: 1px solid #dbe3ee;
  border-radius: 12px;
  background: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.35rem;
  padding: 0.55rem 0.5rem;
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
  border-color: #1d4ed8;
  box-shadow: 0 8px 18px rgba(29, 78, 216, 0.24);
}

.content-layout {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr);
  gap: 0.75rem;
}

.sidebar,
.main-content {
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  background: #fff;
}

.main-content {
  --year-accent: #2563eb;
  display: flex;
  flex-direction: column;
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
  padding: 0.7rem;
  max-height: calc(100vh - 190px);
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
  border: 1px solid #dbe3ee;
  border-radius: 8px;
  background: #fff;
  color: #475569;
  font-size: 0.76rem;
  padding: 0.18rem 0.52rem;
}

.sidebar-content {
  min-height: 1px;
}

.search-wrap input {
  width: 100%;
  border: 1px solid #dbe3ee;
  border-radius: 8px;
  padding: 0.45rem 1.7rem 0.45rem 1.6rem;
  font-size: 0.84rem;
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
  border: 1px solid #dbe3ee;
  border-radius: 8px;
  background: #f8fafc;
  padding: 0.4rem 0.55rem;
  text-align: left;
  font-size: 0.84rem;
  color: #334155;
}

.all-point.active {
  border-color: #60a5fa;
  background: #eff6ff;
}

.tree-root {
  margin-top: 0.55rem;
  display: grid;
  gap: 0.45rem;
}

.chapter-node {
  position: relative;
  padding-left: 0.3rem;
}

.chapter-node::before {
  content: '';
  position: absolute;
  top: 0.25rem;
  bottom: 0.2rem;
  left: 0;
  width: 1px;
  background: #d8e0eb;
}

.chapter-row {
  margin-left: 0.35rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #f8fafc;
  display: flex;
  align-items: center;
}

.chapter-row.active {
  border-color: #60a5fa;
  background: #eff6ff;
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
  padding: 0.38rem 0.48rem;
  font-size: 0.82rem;
}

.chapter-toggle {
  padding: 0.3rem 0.45rem;
  font-size: 0.78rem;
}

.point-list {
  list-style: none;
  margin: 0.3rem 0 0 0.75rem;
  padding: 0;
  display: grid;
  gap: 0.35rem;
}

.point-item {
  width: 100%;
  border: none;
  border-radius: 8px;
  background: #f8fafc;
  padding: 0.36rem 0.46rem 0.52rem;
  text-align: left;
  cursor: pointer;
  position: relative;
  transition: background-color 0.2s ease;
}

.point-item.active {
  background: #eef4ff;
}

.point-item:hover {
  background: #f3f8ff;
}

.point-title {
  display: flex;
  justify-content: flex-start;
  align-items: center;
  gap: 0.34rem;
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
  margin-top: 0.14rem;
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
  left: 0.46rem;
  right: 0.46rem;
  bottom: 0.24rem;
  height: 2px;
  background: #e2e8f0;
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
  right: 0.38rem;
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
  border-bottom: 1px solid #edf2f7;
  padding: 0.72rem 0.8rem;
}

.matrix-head-left {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  min-width: 0;
}

.catalog-btn {
  border: 1px solid #dbe3ee;
  border-radius: 8px;
  background: #f8fafc;
  color: #334155;
  font-size: 0.76rem;
  padding: 0.22rem 0.52rem;
  cursor: pointer;
}

.matrix-head h3 {
  margin: 0;
  font-size: 0.95rem;
  color: #0f172a;
}

.matrix-head span {
  color: #64748b;
  font-size: 0.8rem;
}

.matrix-scroll {
  padding: 0.75rem;
  max-height: calc(100vh - 260px);
  overflow: auto;
}

.q-grid {
  display: grid;
  gap: 0.62rem;
}

.year-group {
  display: grid;
  grid-template-columns: repeat(10, minmax(0, 1fr));
  gap: 0.46rem;
  padding-top: 0.2rem;
}

.year-split {
  position: sticky;
  top: 0;
  z-index: 6;
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  gap: 0.36rem;
  font-size: 0.75rem;
  color: #475569;
  font-weight: 600;
  padding: 0.2rem 0.12rem;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(3px);
  border-bottom: 1px solid #e7edf6;
}

.year-split::before {
  content: '';
  width: 3px;
  height: 0.95rem;
  border-radius: 999px;
  background: var(--year-accent);
}

.year-label {
  letter-spacing: 0.01em;
}

.q-cell {
  aspect-ratio: 1 / 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.08rem;
  border-radius: 9px;
  border: 1px solid rgba(148, 163, 184, 0.45);
  color: #334155;
  background: #f8fafc;
  cursor: pointer;
}

.q-year {
  font-size: 0.62rem;
  line-height: 1;
  color: #64748b;
  font-weight: 500;
}

.q-id {
  font-size: 0.96rem;
  line-height: 1;
  font-weight: 700;
}

.q-cell.era-old {
  background: #f8fafc;
}

.q-cell.era-recent {
  background: #eef2f7;
}

.q-cell.chosen {
  border-color: #3b82f6;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2);
}

.q-cell.tone-unseen { background: #eef2f7; }
.q-cell.tone-learned { background: #dcfce7; color: #166534; }
.q-cell.tone-fuzzy { background: #fef3c7; color: #92400e; }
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

  .year-group {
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
    width: min(86vw, 340px);
    padding: 0.62rem;
    border-radius: 0 12px 12px 0;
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
    margin-bottom: 0.5rem;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid #e2e8f0;
  }

  .matrix-scroll {
    max-height: calc(100vh - 240px);
  }
}

@media (max-width: 560px) {
  .year-group {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}
</style>
