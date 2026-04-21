<script setup>
import { computed, defineAsyncComponent, provide, ref } from 'vue'
import { useRoute } from 'vue-router'
import KnowledgeGuidePanel from '../components/special-practice/KnowledgeGuidePanel.vue'
import NoteSearchHits from '../components/special-practice/NoteSearchHits.vue'
import { normalizeExamCode } from '../router/examRouteContext'
import { useSpecialPracticePage } from '../composables/pages/useSpecialPracticePage'
import { getQuestionStatusToneClass } from '../utils/questionStatus'

const MyNotesPanel = defineAsyncComponent(() => import('../components/special-practice/MyNotesPanel.vue'))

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
    default: '当前筛选下还没有可训练题目，试试切换章节、考点或关键词。'
  }
})

const emit = defineEmits(['select', 'sync-drawer-list'])

const {
  currentSubject,
  selectedChapterId,
  selectedPointId,
  keyword,
  expandedChapterMap,
  subjectNameMap,
  currentTree,
  filteredTree,
  selectedChapter,
  selectedPoint,
  selectedQuestions,
  guideChapters,
  currentGuideState,
  currentPanelTitle,
  groupedSelectedQuestions,
  pointStats,
  highlightKeyword,
  clearKeyword,
  pointProgressText,
  contentMode,
  isMobileLayout,
  isSidebarOpen,
  panelTransitionName,
  openSidebarDrawer,
  closeSidebarDrawer,
  showGuide,
  showPractice,
  showNotes,
  pickSubject,
  chooseChapter,
  handleChapterClick,
  choosePoint,
  choosePointByPointId,
  toggleChapter
} = useSpecialPracticePage(props, emit)

const route = useRoute()
const currentExamCode = computed(() => normalizeExamCode(route?.query?.exam) || '408')

const notesPanelRef = ref(null)

const activePointId = computed(() => {
  // pointId 以 "全部" 为空；只有在选了具体考点时才拉笔记。
  return selectedPoint.value?.pointId || ''
})

const activePointTitle = computed(() => selectedPoint.value?.name || '')

provide('noteSink', {
  async appendPlainSnippet(snippet) {
    showNotes()
    await nextFrame()
    await notesPanelRef.value?.appendPlainSnippet?.(snippet)
  }
})

function nextFrame() {
  return new Promise((resolve) => {
    requestAnimationFrame(() => resolve())
  })
}

function resolvePointTitleFromTree(pointIdCode) {
  const tree = currentTree.value
  if (!tree || !pointIdCode) return ''
  for (const chapter of tree.chapters || []) {
    for (const point of chapter.points || []) {
      if (point.pointId === pointIdCode) return point.name || ''
    }
  }
  return ''
}

async function handleNoteHitPick({ pointId: hitPointId }) {
  const matched = choosePointByPointId(hitPointId)
  if (!matched) {
    clearKeyword()
    showNotes()
    return
  }
  clearKeyword()
  showNotes()
}
</script>

<template>
  <div class="practice-view">
    <header class="practice-header learn-glass-panel">
      <div class="header-main">
        <span class="learn-eyebrow">专项训练</span>
        <h1 class="header-title">按学科拆解考点，连续推进刷题节奏</h1>
        <p class="header-desc">从知识点讲解切到练题矩阵，围绕章节、考点与关键词快速定位你的薄弱点。</p>
      </div>

      <div class="subject-tabs">
        <button
          v-for="subject in subjectConfig"
          :key="subject.key"
          class="subject-tab"
          :class="[subject.tone, { active: currentSubject === subject.key }]"
          @click="pickSubject(subject.key)"
        >
          <span class="tab-icon">{{ subject.icon }}</span>
          <span class="tab-label">{{ subject.name }}</span>
        </button>
      </div>
    </header>

    <div class="practice-layout">
      <div v-if="isMobileLayout && isSidebarOpen" class="drawer-mask" @click="closeSidebarDrawer"></div>

      <aside :class="['practice-sidebar', 'learn-glass-panel', 'learn-soft-scroll', `theme-${currentSubject}`, { 'is-mobile': isMobileLayout, 'is-open': isSidebarOpen }]">
        <div v-if="isMobileLayout" class="drawer-header">
          <span class="drawer-title">知识点目录</span>
          <button type="button" class="drawer-close" @click="closeSidebarDrawer">
            <svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M6 18L18 6M6 6l12 12"></path></svg>
          </button>
        </div>

        <div class="sidebar-body">
          <div class="search-field">
            <span class="search-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="6" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></svg>
            </span>
            <input v-model="keyword" type="text" placeholder="搜索章节 / 考点 / 编码" />
            <button v-if="keyword.trim()" type="button" class="clear-btn" aria-label="清空搜索" @click="clearKeyword">
              <svg viewBox="0 0 16 16" width="12" height="12"><path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
            </button>
          </div>

          <button class="nav-item-all" :class="{ active: selectedChapterId === 'all' }" @click="chooseChapter('all')">
            <span class="nav-text">全部考点</span>
          </button>

          <NoteSearchHits
            :exam-code="currentExamCode"
            :keyword="keyword"
            :point-title-lookup="resolvePointTitleFromTree"
            @pick="handleNoteHitPick"
          />

          <div v-if="filteredTree" class="tree-container">
            <div v-for="chapter in filteredTree.chapters" :key="chapter.id" class="tree-chapter">
              <div
                class="chapter-header"
                :class="{
                  active: selectedChapterId === chapter.id && selectedPointId === 'all',
                  'path-active': selectedChapterId === chapter.id
                }"
              >
                <button type="button" class="chapter-content" @click="handleChapterClick(chapter.id)">
                  <span class="chapter-title" v-html="highlightKeyword(chapter.displayName || chapter.name)"></span>
                  <span class="chapter-stats">
                    {{ chapter.questionCount }} 题 · {{ chapter.pointCount }} 个考点<template v-if="chapter.focus"> · {{ chapter.focus }}</template>
                  </span>
                </button>
                <button type="button" class="chapter-arrow" @click.stop="toggleChapter(chapter.id)">
                  <svg :class="{ 'is-expanded': expandedChapterMap[chapter.id] }" viewBox="0 0 16 16"><path d="M6 4l4 4-4 4" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>
                </button>
              </div>

              <Transition name="tree-collapse">
                <ul v-show="expandedChapterMap[chapter.id]" class="tree-points">
                  <li v-for="point in chapter.points" :key="point.id">
                    <button
                      type="button"
                      class="point-node"
                      :class="{ active: selectedPointId === point.id, 'is-empty': (pointStats[point.id]?.total || 0) === 0 }"
                      @click="choosePoint(chapter.id, point.id)"
                    >
                      <div class="point-info">
                        <span class="point-name" v-html="highlightKeyword(point.name)"></span>
                        <span class="point-code">{{ point.pointId }}</span>
                      </div>
                      <div class="point-status">
                        <span class="point-progress-text">{{ pointProgressText(point.id) }}</span>
                      </div>
                      <div class="progress-track">
                        <div class="progress-fill" :style="{ width: `${pointStats[point.id]?.progress || 0}%` }"></div>
                      </div>
                      <span class="action-hint" aria-hidden="true">
                        <svg viewBox="0 0 16 16"><path d="M6 3l5 5-5 5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>
                      </span>
                    </button>
                  </li>
                </ul>
              </Transition>
            </div>
          </div>
        </div>
      </aside>

      <section :class="['practice-main', 'learn-glass-panel', `theme-${currentSubject}`]">
        <header class="main-header">
          <div class="header-left">
            <button v-if="isMobileLayout" type="button" class="menu-trigger" @click="openSidebarDrawer">
              <svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="M4 6h16M4 12h16M4 18h16"></path></svg>
              <span>目录</span>
            </button>
            <h2 class="section-title">{{ currentPanelTitle }}</h2>
          </div>
          
          <div class="header-right">
            <div class="mode-segment">
              <button type="button" :class="{ active: contentMode === 'guide' }" @click="showGuide">知识点讲解</button>
              <button type="button" :class="{ active: contentMode === 'practice' }" @click="showPractice">练题矩阵</button>
              <button type="button" :class="{ active: contentMode === 'notes' }" @click="showNotes">我的笔记</button>
            </div>
          </div>
        </header>

        <div class="main-body learn-soft-scroll">
          <Transition :name="panelTransitionName" mode="out-in">
            <KnowledgeGuidePanel
              v-if="contentMode === 'guide'"
              :key="`guide-${currentSubject}-${selectedChapterId}-${selectedPointId}`"
              :subject-name="subjectNameMap[currentSubject] || currentSubject"
              :chapters="guideChapters"
              :chapter="selectedChapter"
              :point="selectedPoint"
              :related-questions="selectedQuestions"
              :guide="currentGuideState.guide"
              :resolved-kind="currentGuideState.resolvedKind"
              :has-exact-match="currentGuideState.hasExactMatch"
              :guide-loading="currentGuideState.requestState === 'loading'"
              :guide-error="currentGuideState.errorText"
              @open-practice="showPractice"
            />

            <MyNotesPanel
              v-else-if="contentMode === 'notes'"
              ref="notesPanelRef"
              :key="`notes-${currentSubject}-${activePointId || 'none'}`"
              :exam-code="currentExamCode"
              :point-id="activePointId"
              :point-title="activePointTitle"
            />

            <div v-else-if="selectedQuestions.length > 0" :key="`${currentSubject}-${selectedChapterId}-${selectedPointId}`" class="question-matrix">
              <div
                v-for="typeGroup in groupedSelectedQuestions"
                :key="typeGroup.key"
                class="matrix-group"
              >
                <div class="group-divider">
                  <div class="divider-info">
                    <span class="divider-title">
                      {{ typeGroup.rangeLabel ? `${typeGroup.label}（${typeGroup.rangeLabel}）` : typeGroup.label }}
                    </span>
                    <span class="divider-desc">{{ typeGroup.description }}</span>
                  </div>
                  <span class="divider-count">{{ typeGroup.questions.length }} 题</span>
                </div>
                
                <div class="matrix-grid">
                  <button
                    v-for="question in typeGroup.questions"
                    :key="question.key"
                    class="question-card"
                    :class="[
                      getQuestionStatusToneClass(question.status, 'tone'),
                      { 'is-selected': selectedQuestionUid === question.questionUid && activeQuestionYear === question.year },
                      Number(question.year) >= 2020 ? 'is-recent' : 'is-classic'
                    ]"
                    :title="`${question.year}年真题 · 第 ${question.id} 题`"
                    @click="emit('select', { ...question, mode: 'practice', sourceWorkspace: 'practice' })"
                  >
                    <span class="q-badge">{{ String(question.year).slice(-2) }}</span>
                    <span class="q-number">{{ question.id }}</span>
                  </button>
                </div>
              </div>
            </div>
            
            <div v-else key="empty" class="empty-state learn-inline-state">
              <div class="empty-content">
                <svg viewBox="0 0 24 24" width="48" height="48" stroke="currentColor" stroke-width="1.5" fill="none" class="empty-icon" stroke-linecap="round" stroke-linejoin="round"><path d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 002-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"></path></svg>
                <p>{{ emptyText }}</p>
              </div>
            </div>
          </Transition>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.practice-view {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  padding: 0.5rem 0 1rem;
  min-height: 100%;
  background: var(--learn-page-bg);
}

.practice-header {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  padding: 1.5rem 1.75rem;
  border-radius: 20px;
}

.header-main {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.header-title {
  margin: 0;
  font-size: clamp(1.5rem, 2.5vw, 2rem);
  font-weight: 800;
  color: var(--learn-text-strong);
  line-height: 1.2;
  letter-spacing: -0.02em;
}

.header-desc {
  margin: 0;
  font-size: 1rem;
  color: var(--learn-text-body);
  line-height: 1.6;
  max-width: 48rem;
}

.subject-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.subject-tab {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.625rem 1rem;
  border-radius: 999px;
  border: 1px solid var(--learn-line-soft);
  background: var(--learn-panel-bg-solid);
  color: var(--learn-text-body);
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: var(--learn-panel-shadow-soft);
}

.subject-tab .tab-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.5rem;
  height: 1.5rem;
  border-radius: 8px;
  font-size: 0.875rem;
}

.subject-tab.ds .tab-icon { background: #e0e7ff; color: #3730a3; }
.subject-tab.co .tab-icon { background: #fce7f3; color: #9d174d; }
.subject-tab.os .tab-icon { background: #dcfce7; color: #166534; }
.subject-tab.cn .tab-icon { background: #ffedd5; color: #9a3412; }

.subject-tab:hover {
  background: var(--learn-hover-bg, #f8fafc);
  transform: translateY(-1px);
}

.subject-tab.active {
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 54%, #1d4ed8 100%);
  border-color: transparent;
  color: #ffffff;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
}

.practice-layout {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr);
  gap: 1.25rem;
  align-items: start;
}

.practice-sidebar {
  position: sticky;
  top: 1rem;
  height: calc(100vh - 2rem);
  display: flex;
  flex-direction: column;
  border-radius: 20px;
  overflow: hidden;
}

.sidebar-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.search-field {
  position: relative;
  display: flex;
  align-items: center;
}

.search-field .search-icon {
  position: absolute;
  left: 0.75rem;
  color: #94a3b8;
  display: flex;
}

.search-field .search-icon svg {
  width: 1rem;
  height: 1rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
}

.search-field input {
  width: 100%;
  padding: 0.625rem 2.25rem;
  border-radius: 12px;
  border: 1px solid var(--learn-line-soft);
  background: var(--learn-input-bg, #ffffff);
  color: var(--learn-text-strong);
  font-size: 0.875rem;
  transition: all 0.2s ease;
}

.search-field input:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
}

.clear-btn {
  position: absolute;
  right: 0.75rem;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 1.25rem;
  height: 1.25rem;
  border-radius: 50%;
  background: #e2e8f0;
  color: #64748b;
  border: none;
  cursor: pointer;
}

.clear-btn svg {
  width: 0.75rem;
  height: 0.75rem;
  stroke: currentColor;
  stroke-width: 2;
}

.clear-btn:hover {
  background: #cbd5e1;
  color: #334155;
}

.nav-item-all {
  width: 100%;
  text-align: left;
  padding: 0.75rem 1rem;
  border-radius: 12px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--learn-text-strong);
  font-weight: 600;
  font-size: 0.9375rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.nav-item-all:hover {
  background: var(--learn-hover-bg, #f1f5f9);
}

.nav-item-all.active {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #1d4ed8;
}

.tree-container {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.tree-chapter {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.chapter-header {
  display: flex;
  align-items: center;
  border-radius: 12px;
  transition: all 0.2s ease;
  border: 1px solid transparent;
}

.chapter-header:hover {
  background: var(--learn-hover-bg, #f1f5f9);
}

.chapter-header.active {
  background: #eff6ff;
  border-color: #bfdbfe;
}

.chapter-header.path-active {
  background: var(--learn-hover-bg, #f8fafc);
}

.chapter-content {
  flex: 1;
  text-align: left;
  padding: 0.75rem 0.5rem 0.75rem 1rem;
  background: transparent;
  border: none;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.chapter-title {
  font-weight: 600;
  font-size: 0.875rem;
  color: var(--learn-text-strong);
  line-height: 1.4;
}

.chapter-header.active .chapter-title,
.chapter-header.path-active .chapter-title {
  color: #1d4ed8;
}

.chapter-stats {
  font-size: 0.75rem;
  color: var(--learn-text-muted);
}

.chapter-arrow {
  padding: 0.75rem;
  background: transparent;
  border: none;
  cursor: pointer;
  color: #64748b;
  display: flex;
  align-items: center;
  justify-content: center;
}

.chapter-arrow svg {
  width: 1rem;
  height: 1rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  transition: transform 0.2s ease;
}

.chapter-arrow svg.is-expanded {
  transform: rotate(90deg);
}

.tree-points {
  list-style: none;
  margin: 0 0 0 1rem;
  padding: 0 0 0 0.5rem;
  border-left: 1px solid var(--learn-line-soft);
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.point-node {
  width: 100%;
  text-align: left;
  padding: 0.625rem 0.75rem;
  border-radius: 10px;
  background: transparent;
  border: 1px solid transparent;
  cursor: pointer;
  position: relative;
  transition: all 0.2s ease;
}

.point-node:hover {
  background: var(--learn-hover-bg, #f1f5f9);
}

.point-node.active {
  background: #eff6ff;
  border-color: #bfdbfe;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}

.point-node.is-empty {
  opacity: 0.6;
}

.point-info {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.25rem;
}

.point-name {
  font-weight: 500;
  font-size: 0.8125rem;
  color: var(--learn-text-strong);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.point-code {
  font-size: 0.6875rem;
  color: var(--learn-text-muted);
  background: var(--learn-bg-muted, #f1f5f9);
  padding: 0.125rem 0.375rem;
  border-radius: 4px;
}

.point-status {
  font-size: 0.6875rem;
  color: var(--learn-text-soft);
  margin-bottom: 0.375rem;
}

.progress-track {
  height: 4px;
  background: var(--learn-line-soft);
  border-radius: 2px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: #3b82f6;
  border-radius: 2px;
  transition: width 0.3s ease;
}

.practice-sidebar.theme-ds .progress-fill { background: #3b82f6; }
.practice-sidebar.theme-co .progress-fill { background: #14b8a6; }
.practice-sidebar.theme-os .progress-fill { background: #f97316; }
.practice-sidebar.theme-cn .progress-fill { background: #8b5cf6; }

.action-hint {
  position: absolute;
  right: 0.5rem;
  top: 50%;
  transform: translateY(-50%) translateX(-4px);
  color: #3b82f6;
  opacity: 0;
  transition: all 0.2s ease;
}

.action-hint svg {
  width: 1rem;
  height: 1rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
}

.point-node:hover .action-hint {
  opacity: 1;
  transform: translateY(-50%) translateX(0);
}

.practice-main {
  display: flex;
  flex-direction: column;
  border-radius: 20px;
  min-height: calc(100vh - 2rem);
  overflow: hidden;
}

.main-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.75rem;
  border-bottom: 1px solid var(--learn-line-soft);
  background: rgba(255, 255, 255, 0.6);
  backdrop-filter: blur(12px);
  gap: 1rem;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.menu-trigger {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  padding: 0.5rem 0.75rem;
  border-radius: 8px;
  background: var(--learn-panel-bg-solid);
  border: 1px solid var(--learn-line-soft);
  color: var(--learn-text-strong);
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
}

.section-title {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 700;
  color: var(--learn-text-strong);
}

.mode-segment {
  display: flex;
  background: var(--learn-bg-muted, #f1f5f9);
  padding: 0.25rem;
  border-radius: 10px;
}

.mode-segment button {
  padding: 0.5rem 1rem;
  border: none;
  background: transparent;
  color: var(--learn-text-body);
  font-size: 0.875rem;
  font-weight: 500;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.mode-segment button.active {
  background: #ffffff;
  color: #1d4ed8;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.main-body {
  flex: 1;
  padding: 1.5rem 1.75rem;
  overflow-y: auto;
}

.question-matrix {
  display: flex;
  flex-direction: column;
  gap: 2rem;
  max-width: 1200px;
  margin: 0 auto;
}

.matrix-group {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.group-divider {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.75rem 1rem;
  background: var(--learn-bg-muted, #f8fafc);
  border-radius: 12px;
  border-left: 4px solid #3b82f6;
}

.divider-info {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.divider-title {
  font-weight: 600;
  font-size: 0.9375rem;
  color: var(--learn-text-strong);
}

.divider-desc {
  font-size: 0.8125rem;
  color: var(--learn-text-muted);
}

.divider-count {
  font-size: 0.8125rem;
  font-weight: 600;
  color: #64748b;
  background: #e2e8f0;
  padding: 0.25rem 0.625rem;
  border-radius: 999px;
}

.matrix-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(4.5rem, 1fr));
  gap: 0.75rem;
}

.question-card {
  aspect-ratio: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.25rem;
  border-radius: 12px;
  border: 1px solid var(--learn-line-soft);
  background: var(--learn-panel-bg-solid);
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}

.question-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 16px rgba(0, 0, 0, 0.06);
  border-color: #cbd5e1;
}

.question-card.is-selected {
  border-color: #3b82f6;
  background: #eff6ff;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2);
}

.q-badge {
  font-size: 0.6875rem;
  font-weight: 600;
  color: #64748b;
  background: #f1f5f9;
  padding: 0.125rem 0.375rem;
  border-radius: 4px;
}

.question-card.is-selected .q-badge {
  background: #dbeafe;
  color: #1d4ed8;
}

.q-number {
  font-size: 1.125rem;
  font-weight: 700;
  color: var(--learn-text-strong);
}

.question-card.tone-unanswered,
.question-card.tone-answered { background: #f8fafc; }
.question-card.tone-correct { background: #f0fdf4; border-color: #bbf7d0; }
.question-card.tone-correct .q-number { color: #166534; }
.question-card.tone-wrong { background: #fef2f2; border-color: #fecaca; }
.question-card.tone-wrong .q-number { color: #991b1b; }

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 4rem 2rem;
  text-align: center;
}

.empty-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1rem;
  color: var(--learn-text-muted);
}

.empty-icon {
  color: #cbd5e1;
}

.tree-collapse-enter-active,
.tree-collapse-leave-active {
  transition: all 0.3s ease;
  max-height: 1000px;
  opacity: 1;
  overflow: hidden;
}

.tree-collapse-enter-from,
.tree-collapse-leave-to {
  max-height: 0;
  opacity: 0;
}

:deep(.match-highlight) {
  color: #2563eb;
  font-weight: 700;
}

@media (max-width: 1024px) {
  .practice-layout {
    grid-template-columns: 1fr;
  }
  
  .practice-sidebar {
    display: none;
  }

  .practice-sidebar.is-mobile {
    display: flex;
    position: fixed;
    top: 0;
    left: 0;
    width: 320px;
    height: 100vh;
    z-index: 50;
    border-radius: 0;
    transform: translateX(-100%);
    transition: transform 0.3s ease;
  }

  .practice-sidebar.is-mobile.is-open {
    transform: translateX(0);
  }

  .drawer-mask {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.4);
    z-index: 40;
    backdrop-filter: blur(2px);
  }

  .drawer-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 1.25rem;
    border-bottom: 1px solid var(--learn-line-soft);
  }

  .drawer-title {
    font-size: 1.125rem;
    font-weight: 700;
    color: var(--learn-text-strong);
  }

  .drawer-close {
    background: transparent;
    border: none;
    color: #64748b;
    cursor: pointer;
    padding: 0.5rem;
    border-radius: 8px;
  }
  
  .drawer-close:hover {
    background: #f1f5f9;
  }
}

@media (max-width: 640px) {
  .practice-header {
    padding: 1.25rem;
  }

  .main-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 1rem;
    padding: 1.25rem;
  }

  .header-left, .header-right {
    width: 100%;
  }

  .mode-segment {
    width: 100%;
    display: grid;
    grid-template-columns: 1fr 1fr;
  }

  .matrix-grid {
    grid-template-columns: repeat(auto-fill, minmax(3.5rem, 1fr));
  }
  
  .q-number {
    font-size: 1rem;
  }
  
  .group-divider {
    flex-direction: column;
    align-items: flex-start;
    gap: 0.5rem;
  }
}
</style>
