<script setup>
/**
 * SpecialPracticeView
 * 专项刷题视图，负责知识点目录筛选与题目矩阵联动。
 */
import KnowledgeGuidePanel from '../components/special-practice/KnowledgeGuidePanel.vue'
import { useSpecialPracticePage } from '../composables/pages/useSpecialPracticePage'
import { getQuestionStatusToneClass } from '../utils/questionStatus'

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
  pickSubject,
  chooseChapter,
  handleChapterClick,
  choosePoint,
  toggleChapter
} = useSpecialPracticePage(props, emit)
</script>

<template>
  <section class="special-layout">
    <header class="workspace-head learn-glass-panel learn-hero-panel">
      <span class="workspace-eyebrow learn-eyebrow">专项训练</span>
      <div class="workspace-copy">
        <h2>按学科拆解考点，连续推进刷题节奏</h2>
        <p>从知识点讲解切到练题矩阵，围绕章节、考点与关键词快速定位你的薄弱点。</p>
      </div>
    </header>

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

      <aside :class="['sidebar', 'learn-soft-scroll', `subject-${currentSubject}`, { mobile: isMobileLayout, open: isSidebarOpen }]">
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
                <button type="button" class="chapter-main" @click="handleChapterClick(chapter.id)">
                  <span class="chapter-copy">
                    <span class="chapter-name" v-html="highlightKeyword(chapter.displayName || chapter.name)"></span>
                    <small class="chapter-meta">
                      {{ chapter.questionCount }} 题 · {{ chapter.pointCount }} 个考点<span v-if="chapter.focus"> · {{ chapter.focus }}</span>
                    </small>
                  </span>
                </button>
                <button type="button" class="chapter-toggle" @click.stop="toggleChapter(chapter.id)">{{ expandedChapterMap[chapter.id] ? '▾' : '▸' }}</button>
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

      <section :class="['main-content', 'learn-glass-panel', `subject-${currentSubject}`]">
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

        <div class="matrix-scroll learn-soft-scroll">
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

            <div v-else-if="selectedQuestions.length > 0" :key="`${currentSubject}-${selectedChapterId}-${selectedPointId}`" class="q-grid">
              <div
                v-for="typeGroup in groupedSelectedQuestions"
                :key="typeGroup.key"
                class="type-group"
              >
                <div class="type-split learn-glass-card">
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
            <div v-else key="empty" class="empty-tip learn-inline-state">{{ emptyText }}</div>
          </Transition>
        </div>
      </section>
    </div>
  </section>
</template>

<style scoped>
.special-layout {
  display: grid;
  gap: 1.15rem;
  padding: 0.3rem 0 0.5rem;
  background: var(--learn-page-bg);
}

.workspace-head {
  display: grid;
  gap: 0.42rem;
  padding: 1.1rem 1.16rem;
}

.workspace-eyebrow {
  letter-spacing: 0.04em;
}

.workspace-copy {
  display: grid;
  gap: 0.32rem;
}

.workspace-copy h2 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: clamp(1.42rem, 2.3vw, 1.9rem);
  line-height: 1.12;
  font-weight: 800;
  letter-spacing: -0.04em;
}

.workspace-copy p {
  margin: 0;
  color: var(--learn-text-body);
  line-height: 1.62;
  font-size: 0.95rem;
}

.subject-switcher {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.65rem;
}

.subject-chip {
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  background: var(--learn-panel-bg-solid);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.42rem;
  padding: 0.62rem 0.72rem;
  font-size: 0.86rem;
  color: var(--learn-text-body);
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: var(--learn-panel-shadow-soft);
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
  border-color: rgba(191, 219, 254, 0.88);
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 54%, #1d4ed8 100%);
  color: #fff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 14px 24px rgba(37, 99, 235, 0.2);
}

.subject-chip:hover:not(.active) {
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.8) 0%, rgba(224, 231, 255, 0.7) 100%);
  color: var(--learn-text-strong);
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
  border: 1px solid var(--learn-line-soft);
  background: var(--learn-panel-bg-solid);
  box-shadow: var(--learn-panel-shadow);
  backdrop-filter: blur(18px);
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
  border: 1px solid var(--learn-line-muted);
  border-radius: 999px;
  background: var(--learn-ghost-soft);
  color: var(--learn-text-body);
  font-size: 0.8rem;
  font-weight: 700;
  min-height: 2rem;
  padding: 0.26rem 0.7rem;
  line-height: 1;
  cursor: pointer;
  box-shadow: var(--learn-panel-shadow-soft);
}

.sidebar-content {
  min-height: 1px;
}

.search-wrap input {
  width: 100%;
  border: 1px solid rgba(226, 232, 240, 0.86);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.76);
  padding: 0.45rem 1.7rem 0.45rem 1.6rem;
  font-size: 0.84rem;
  color: var(--learn-text-body);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
}

.search-wrap input:focus {
  outline: none;
  background: #ffffff;
  border-color: rgba(191, 219, 254, 0.92);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.12);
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
  border: 1px solid transparent;
  border-radius: 14px;
  background: transparent;
  padding: 0.62rem 0.86rem;
  text-align: left;
  font-size: 0.84rem;
  color: var(--learn-text-body);
  font-weight: 700;
  cursor: pointer;
  transition: all 0.2s ease;
}

.all-point:hover {
  background: rgba(248, 250, 252, 0.9);
}

.all-point.active {
  border-color: rgba(191, 219, 254, 0.9);
  background: rgba(239, 246, 255, 0.86);
  color: var(--learn-primary-strong);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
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
  border: 1px solid transparent;
  border-radius: 14px;
  background: transparent;
  display: flex;
  align-items: center;
  transition: all 0.2s ease;
}

.chapter-row:hover {
  background: rgba(248, 250, 252, 0.9);
}

.chapter-row.active {
  border-color: rgba(191, 219, 254, 0.84);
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
  border: 1px solid transparent;
  border-radius: 14px;
  background: transparent;
  padding: 0.62rem 0.86rem 0.78rem 1rem;
  text-align: left;
  cursor: pointer;
  position: relative;
  transition: all 0.2s ease;
}

.point-item.active {
  border-color: rgba(191, 219, 254, 0.9);
  background: rgba(239, 246, 255, 0.84);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
}

.point-item.active:hover {
  background: rgba(239, 246, 255, 0.92);
}

.point-item:hover {
  background: rgba(248, 250, 252, 0.88);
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
  border-bottom: 1px solid rgba(255, 255, 255, 0.78);
  padding: 1rem 1.2rem 0.86rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.86) 0%, rgba(248, 250, 252, 0.74) 100%);
  backdrop-filter: blur(18px);
}

.matrix-head-left {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  min-width: 0;
}

.catalog-btn {
  border: 1px solid var(--learn-line-muted);
  border-radius: 999px;
  background: var(--learn-ghost-soft);
  color: var(--learn-text-body);
  font-size: 0.8rem;
  font-weight: 700;
  min-height: 2rem;
  padding: 0.28rem 0.72rem;
  line-height: 1;
  cursor: pointer;
  flex-shrink: 0;
  box-shadow: var(--learn-panel-shadow-soft);
}

.matrix-head h3 {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 700;
  line-height: 1.15;
  color: var(--learn-text-strong);
}

.matrix-head span {
  color: var(--learn-text-muted);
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
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  background: var(--learn-panel-bg-solid);
  max-width: 100%;
  box-shadow: var(--learn-panel-shadow-soft);
}

.content-mode-switch button {
  border: none;
  background: transparent;
  color: var(--learn-text-muted);
  border-radius: 999px;
  font-size: 0.76rem;
  font-weight: 700;
  padding: 0.34rem 0.68rem;
  cursor: pointer;
  transition: all 0.18s ease;
  white-space: nowrap;
}

.content-mode-switch button.active {
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 54%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 12px 22px rgba(37, 99, 235, 0.2);
}

.matrix-scroll {
  padding: 1rem 1.15rem 1.15rem;
  max-height: calc(100vh - 260px);
  max-height: calc(100dvh - 260px);
  overflow: auto;
}

.sidebar,
.matrix-scroll {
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
  color: var(--learn-text-body);
  font-size: 0.82rem;
  font-weight: 700;
}

.type-split-copy small {
  color: var(--learn-text-soft);
  font-size: 0.7rem;
  line-height: 1.5;
}

.type-count {
  flex-shrink: 0;
  color: var(--learn-text-muted);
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
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.78);
  color: var(--learn-text-body);
  background: var(--learn-panel-bg-solid);
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: var(--learn-panel-shadow-soft);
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
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.92) 0%, rgba(241, 245, 249, 0.84) 100%);
}

.q-cell.era-recent {
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.82) 0%, rgba(238, 242, 255, 0.86) 100%);
}

.q-cell:hover {
  transform: translateY(-2px);
  background: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 16px 30px rgba(15, 23, 42, 0.08);
}

.q-cell.chosen {
  background: #ffffff;
  box-shadow:
    0 0 0 2px rgba(59, 130, 246, 0.18),
    0 14px 24px rgba(37, 99, 235, 0.14);
}

.q-cell.tone-unanswered,
.q-cell.tone-answered { background: #eef2f7; }
.q-cell.tone-correct { background: #dcfce7; color: #166534; }
.q-cell.tone-wrong { background: #fee2e2; color: #991b1b; }

.empty-tip {
  padding: 0.95rem 1rem;
  color: var(--learn-text-body);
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
