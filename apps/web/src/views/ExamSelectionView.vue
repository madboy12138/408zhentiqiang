<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'
import {
  listExamWorkspaceCategories,
  requireExamWorkspaceCard
} from '@408zhentiqiang/frontend-shared/exams/workspace'
import ExamWorkspaceIllustration from '../components/workspace/ExamWorkspaceIllustration.vue'
import { useAuth } from '../composables/useAuth'
import { useExamNavigationPreferences } from '../composables/useExamNavigationPreferences'
import { buildWorkspaceAccentStyle } from '../utils/examWorkspaceVisuals'
import { resolveExamSelectionRedirectTarget } from '../router/examRouteContext'
import { resolveExamSwitchNavigationLocation } from '../router/examSwitchRouteContext'

const route = useRoute()
const router = useRouter()
const {
  isLoggedIn,
  userName,
  userAccount,
  userAvatar,
  openLoginDialog,
  openRegisterDialog,
  openAvatarDialog,
  logout
} = useAuth()

const CATEGORY_TABS = Object.freeze(listExamWorkspaceCategories())
const activeExamCode = ref('')
const activeCategory = ref('major')
const locatedExamCode = ref('')
const searchTerm = ref('')
const redirectTarget = computed(() => resolveExamSelectionRedirectTarget(route.query))
const navigationScopeKey = computed(() => String(userAccount.value || 'guest').trim() || 'guest')
const { favoriteExamCodes, recentExamCodes, toggleFavorite } = useExamNavigationPreferences(navigationScopeKey)

function createSearchText(examDefinition, workspaceCard) {
  return [
    examDefinition.code,
    examDefinition.name,
    workspaceCard.title,
    workspaceCard.subtitle,
    ...(workspaceCard.searchAliases || [])
  ]
    .join(' ')
    .toLowerCase()
}

const exams = computed(() =>
  listExamDefinitions().map((examDefinition) => {
    const workspaceCard = requireExamWorkspaceCard(examDefinition.code)
    return {
      ...examDefinition,
      cardTitle: workspaceCard.title,
      cardSubtitle: workspaceCard.subtitle,
      iconKey: workspaceCard.iconKey,
      accentTone: workspaceCard.accentTone,
      categoryKey: workspaceCard.categoryKey,
      categoryLabel: workspaceCard.categoryLabel,
      searchText: createSearchText(examDefinition, workspaceCard),
      accentStyle: buildWorkspaceAccentStyle(workspaceCard)
    }
  })
)

const examMap = computed(() => new Map(exams.value.map((exam) => [exam.code, exam])))
const favoriteExamSet = computed(() => new Set(favoriteExamCodes.value))
const recentExamSet = computed(() => new Set(recentExamCodes.value))
const normalizedSearchTerm = computed(() => searchTerm.value.trim().toLowerCase())
const searchResults = computed(() => {
  if (!normalizedSearchTerm.value) return []
  return exams.value.filter((exam) => exam.searchText.includes(normalizedSearchTerm.value))
})
const activeCategoryExams = computed(() => exams.value.filter((exam) => exam.categoryKey === activeCategory.value))
const favoriteExams = computed(() =>
  favoriteExamCodes.value.map((examCode) => examMap.value.get(examCode)).filter(Boolean)
)
const recentExams = computed(() =>
  recentExamCodes.value
    .filter((examCode) => !favoriteExamSet.value.has(examCode))
    .map((examCode) => examMap.value.get(examCode))
    .filter(Boolean)
)

let navigationTimer = 0

function clearNavigationTimer() {
  if (!navigationTimer) return
  window.clearTimeout(navigationTimer)
  navigationTimer = 0
}

function clearSearch() {
  searchTerm.value = ''
  locatedExamCode.value = ''
}

function handleCategoryChange(categoryKey) {
  activeCategory.value = categoryKey
  const locatedExam = examMap.value.get(locatedExamCode.value)
  if (!locatedExam || locatedExam.categoryKey !== categoryKey) {
    locatedExamCode.value = ''
  }
}

function handleLocateExam(exam) {
  activeCategory.value = exam.categoryKey
  locatedExamCode.value = exam.code
}

function handleToggleFavorite(examCode) {
  toggleFavorite(examCode)
}

function handleEnterExam(examCode) {
  if (activeExamCode.value) return
  activeExamCode.value = examCode
  clearNavigationTimer()
  navigationTimer = window.setTimeout(async () => {
    try {
      await router.replace(resolveExamSwitchNavigationLocation(redirectTarget.value, examCode))
    } finally {
      activeExamCode.value = ''
    }
  }, 120)
}

function handleLoginClick() {
  openLoginDialog()
}

function handleRegisterClick() {
  openRegisterDialog()
}

function handleProfileClick() {
  openAvatarDialog()
}

function isExamLocated(examCode) {
  return locatedExamCode.value === examCode
}

onBeforeUnmount(() => {
  clearNavigationTimer()
})
</script>

<template>
  <section class="welcome-view">
    <div class="welcome-background" aria-hidden="true">
      <div class="welcome-grid"></div>
      <div class="welcome-grid welcome-grid-secondary"></div>
    </div>

    <header class="welcome-header">
      <div class="welcome-brand">
        <span class="brand-mark">&lt;/&gt;</span>
        <div class="brand-copy">
          <strong>考研真题墙</strong>
          <span>Exam Workspace</span>
        </div>
      </div>

      <div class="welcome-auth">
        <template v-if="!isLoggedIn">
          <button type="button" class="auth-button auth-button-secondary" @click="handleLoginClick">登录</button>
          <button type="button" class="auth-button auth-button-primary" @click="handleRegisterClick">
            免费注册
          </button>
        </template>
        <template v-else>
          <button type="button" class="auth-profile user-pill" :title="userName" @click="handleProfileClick">
            <img :src="userAvatar" :alt="`${userName || '用户'}头像`" class="auth-avatar user-avatar" />
            <span class="user-name">{{ userName }}</span>
          </button>
          <button type="button" class="auth-button logout-btn" @click="logout">退出</button>
        </template>
      </div>
    </header>

    <main class="welcome-main">
      <section class="welcome-hero">
        <div class="welcome-copy">
          <p class="welcome-eyebrow">统一考试入口</p>
          <h1>先选分类，再进入考试</h1>
          <p>业务上下文始终只有 exam。专业课、公共课、我的科目、最近学习都只服务导航效率。</p>
        </div>

        <div class="quick-groups">
          <section v-if="favoriteExams.length" class="quick-group">
            <header class="quick-group-header">
              <strong>我的科目</strong>
              <span>仅来自主动收藏</span>
            </header>
            <div class="quick-chip-list">
              <button
                v-for="exam in favoriteExams"
                :key="`favorite-${exam.code}`"
                type="button"
                class="quick-chip"
                @click="handleLocateExam(exam)"
              >
                <span>{{ exam.cardTitle }}</span>
                <small>{{ exam.categoryLabel }}</small>
              </button>
            </div>
          </section>

          <section v-if="recentExams.length" class="quick-group">
            <header class="quick-group-header">
              <strong>最近学习</strong>
              <span>仅来自真实学习或进入 landing</span>
            </header>
            <div class="quick-chip-list">
              <button
                v-for="exam in recentExams"
                :key="`recent-${exam.code}`"
                type="button"
                class="quick-chip"
                @click="handleLocateExam(exam)"
              >
                <span>{{ exam.cardTitle }}</span>
                <small>{{ exam.categoryLabel }}</small>
              </button>
            </div>
          </section>
        </div>

        <div class="welcome-controls">
          <label class="welcome-search">
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <circle cx="9" cy="9" r="5.5" />
              <path d="M13.2 13.2 17 17" />
            </svg>
            <input v-model="searchTerm" type="search" placeholder="跨分类搜索科目代码、名称或别名" />
            <button v-if="searchTerm" type="button" class="search-clear" aria-label="清空搜索" @click="clearSearch">
              <svg viewBox="0 0 20 20" aria-hidden="true">
                <path d="M6 6 14 14M14 6 6 14" />
              </svg>
            </button>
          </label>
        </div>
      </section>

      <section v-if="searchResults.length" class="search-panel" aria-live="polite">
        <header class="section-header">
          <div>
            <p class="section-eyebrow">跨分类搜索结果</p>
            <h2>先定位，再进入考试</h2>
          </div>
          <span class="section-tip">点击结果只切换到对应分类，不会直接进入 exam</span>
        </header>

        <div class="search-result-list">
          <button
            v-for="exam in searchResults"
            :key="`search-${exam.code}`"
            type="button"
            class="search-result-item"
            :class="{ 'is-located': isExamLocated(exam.code) }"
            @click="handleLocateExam(exam)"
          >
            <div class="search-result-copy">
              <span class="search-result-category">{{ exam.categoryLabel }}</span>
              <strong>{{ exam.cardTitle }}</strong>
              <p>{{ exam.cardSubtitle }}</p>
            </div>
            <span class="search-result-action">{{ isExamLocated(exam.code) ? '已定位' : '定位到该科目' }}</span>
          </button>
        </div>
      </section>

      <section class="category-panel">
        <header class="section-header">
          <div>
            <p class="section-eyebrow">第一层分类</p>
            <h2>选择考试分类</h2>
          </div>
        </header>

        <nav class="welcome-category-tabs" aria-label="考试分类">
          <button
            v-for="tab in CATEGORY_TABS"
            :key="tab.key"
            type="button"
            class="category-tab"
            :class="{ 'is-active': activeCategory === tab.key }"
            :aria-pressed="activeCategory === tab.key"
            @click="handleCategoryChange(tab.key)"
          >
            {{ tab.label }}
          </button>
        </nav>
      </section>

      <section class="exam-panel">
        <header class="section-header">
          <div>
            <p class="section-eyebrow">第二层考试</p>
            <h2>{{ CATEGORY_TABS.find((item) => item.key === activeCategory)?.label || '考试' }}</h2>
          </div>
          <span class="section-tip">点击“进入考试”后才会真正写入 exam</span>
        </header>

        <div v-if="activeCategoryExams.length" class="welcome-grid-cards">
          <article
            v-for="exam in activeCategoryExams"
            :key="exam.code"
            class="exam-card"
            :class="{
              'is-active': activeExamCode === exam.code,
              'is-located': isExamLocated(exam.code)
            }"
            :style="exam.accentStyle"
          >
            <div class="exam-card-main">
              <div class="exam-card-copy">
                <span class="exam-category-label">{{ exam.categoryLabel }}</span>
                <h3>{{ exam.cardTitle }}</h3>
                <p class="exam-card-subtitle">{{ exam.cardSubtitle }}</p>
                <span v-if="isExamLocated(exam.code)" class="exam-located-badge">搜索已定位</span>
              </div>

              <div class="exam-card-art" :class="`tone-${exam.accentTone}`" aria-hidden="true">
                <ExamWorkspaceIllustration
                  :icon-key="exam.iconKey"
                  :id-prefix="`workspace-card-${exam.code}`"
                  class="card-illustration"
                />
              </div>
            </div>

            <div class="exam-card-meta">
              <span class="meta-chip">
                <svg viewBox="0 0 20 20" aria-hidden="true">
                  <path d="M4 6.5h12M6.5 4v5M13.5 4v5M5.5 9.5h9v5h-9z" />
                </svg>
                {{ exam.totalScore }} 分
              </span>
              <span class="meta-chip">
                <svg viewBox="0 0 20 20" aria-hidden="true">
                  <circle cx="10" cy="10" r="6.8" />
                  <path d="M10 6.5v4l2.7 1.7" />
                </svg>
                {{ exam.standardDurationMinutes }} 分钟
              </span>
            </div>

            <div class="exam-card-actions">
              <button
                type="button"
                class="favorite-toggle"
                :aria-pressed="favoriteExamSet.has(exam.code)"
                @click="handleToggleFavorite(exam.code)"
              >
                <svg viewBox="0 0 20 20" aria-hidden="true">
                  <path d="M10 2.5 12.3 7l5 .7-3.6 3.5.8 4.9L10 13.9 5.5 16.1l.8-4.9L2.7 7.7l5-.7z" />
                </svg>
                {{ favoriteExamSet.has(exam.code) ? '已收藏' : '收藏到我的科目' }}
              </button>
              <button type="button" class="enter-exam-button" @click="handleEnterExam(exam.code)">
                进入考试
              </button>
            </div>
          </article>
        </div>

        <section v-else class="welcome-empty" aria-live="polite">
          <div class="welcome-empty-art" aria-hidden="true">
            <svg viewBox="0 0 120 120">
              <circle cx="60" cy="60" r="38" fill="rgba(226, 232, 240, 0.26)" />
              <circle cx="60" cy="60" r="27" fill="rgba(255, 255, 255, 0.34)" />
              <path
                d="M38 60h44M60 38v44"
                fill="none"
                stroke="rgba(148, 163, 184, 0.94)"
                stroke-linecap="round"
                stroke-width="5"
              />
            </svg>
          </div>
          <strong>当前分类暂无考试</strong>
          <p>双层结构已经保留，后续考试会直接出现在这里。</p>
        </section>
      </section>
    </main>
  </section>
</template>

<style scoped>
.welcome-view {
  position: relative;
  min-height: 100vh;
  min-height: 100dvh;
  overflow: hidden;
  padding: 1.2rem clamp(1rem, 2.8vw, 2rem) 2rem;
  background: linear-gradient(180deg, #f8fafc 0%, #f5f7fb 56%, #f8fafc 100%);
}

.welcome-background,
.welcome-grid {
  position: absolute;
  inset: 0;
}

.welcome-background {
  pointer-events: none;
}

.welcome-grid {
  background-image:
    linear-gradient(rgba(148, 163, 184, 0.09) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.09) 1px, transparent 1px);
  background-size: 32px 32px;
  mask-image: linear-gradient(180deg, rgba(15, 23, 42, 0.28) 0%, rgba(15, 23, 42, 0.1) 42%, transparent 86%);
}

.welcome-grid-secondary {
  background-size: 128px 128px;
  opacity: 0.3;
}

.welcome-header,
.welcome-main {
  position: relative;
  z-index: 1;
}

.welcome-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.welcome-brand {
  display: inline-flex;
  align-items: center;
  gap: 0.8rem;
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 3rem;
  height: 3rem;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.86);
  border: 1px solid rgba(148, 163, 184, 0.22);
  box-shadow: 0 16px 32px rgba(15, 23, 42, 0.05);
  color: #2563eb;
  font-family: 'Fira Code', 'Courier New', Consolas, Monaco, monospace;
  font-size: 0.95rem;
  font-weight: 700;
}

.brand-copy {
  display: grid;
  gap: 0.18rem;
}

.brand-copy strong {
  color: #0f172a;
  font-size: 1rem;
  font-weight: 800;
}

.brand-copy span {
  color: #64748b;
  font-size: 0.76rem;
  font-weight: 600;
  text-transform: uppercase;
}

.welcome-auth {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
}

.auth-button,
.auth-profile {
  min-height: 2.7rem;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.24);
  background: rgba(255, 255, 255, 0.84);
  color: #0f172a;
  font-size: 0.9rem;
  font-weight: 700;
  box-shadow: 0 16px 30px rgba(15, 23, 42, 0.05);
  backdrop-filter: blur(16px);
}

.auth-button {
  padding: 0.62rem 1rem;
  cursor: pointer;
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    border-color 0.18s ease,
    background 0.18s ease;
}

.auth-button:hover,
.auth-profile:hover {
  transform: translateY(-1px);
  border-color: rgba(37, 99, 235, 0.24);
  box-shadow: 0 18px 34px rgba(15, 23, 42, 0.07);
}

.auth-button-primary {
  border-color: rgba(37, 99, 235, 0.3);
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
}

.auth-profile {
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.38rem 0.85rem 0.38rem 0.45rem;
  cursor: pointer;
}

.auth-avatar {
  width: 1.85rem;
  height: 1.85rem;
  border-radius: 999px;
  object-fit: cover;
  background: #dbeafe;
}

.welcome-main {
  width: min(1320px, 100%);
  margin: 0 auto;
  display: grid;
  gap: 1.4rem;
  padding: clamp(2rem, 7vh, 4rem) 0 0.8rem;
}

.welcome-hero,
.search-panel,
.category-panel,
.exam-panel,
.quick-group {
  display: grid;
  gap: 1rem;
}

.welcome-copy {
  display: grid;
  gap: 0.9rem;
  max-width: 46rem;
  justify-items: center;
  text-align: center;
}

.welcome-copy h1,
.welcome-copy p,
.welcome-copy .welcome-eyebrow,
.section-header h2,
.section-header p {
  margin: 0;
}

.welcome-eyebrow,
.section-eyebrow {
  color: #475569;
  font-size: 0.82rem;
  font-weight: 700;
  text-transform: uppercase;
}

.welcome-copy h1 {
  color: #0f172a;
  font-size: clamp(2.3rem, 3.75vw, 4rem);
  font-weight: 900;
  line-height: 1.02;
}

.welcome-copy p {
  color: #526277;
  font-size: clamp(1rem, 1.4vw, 1.08rem);
  line-height: 1.72;
}

.welcome-controls,
.quick-groups {
  display: grid;
  gap: 0.9rem;
}

.quick-groups {
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
}

.quick-group,
.search-panel,
.category-panel,
.exam-panel {
  padding: 1rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.74);
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.05);
  backdrop-filter: blur(16px);
}

.quick-group-header,
.section-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.quick-group-header strong,
.section-header h2 {
  color: #0f172a;
  font-size: 1.1rem;
  font-weight: 800;
}

.quick-group-header span,
.section-tip {
  color: #64748b;
  font-size: 0.82rem;
  line-height: 1.5;
}

.quick-chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
}

.quick-chip {
  display: grid;
  gap: 0.12rem;
  min-width: 0;
  padding: 0.6rem 0.78rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: #ffffff;
  text-align: left;
  cursor: pointer;
}

.quick-chip span {
  color: #0f172a;
  font-size: 0.88rem;
  font-weight: 700;
}

.quick-chip small {
  color: #64748b;
  font-size: 0.76rem;
}

.welcome-search {
  display: inline-flex;
  align-items: center;
  gap: 0.7rem;
  min-height: 2.85rem;
  width: min(100%, 28rem);
  padding: 0.25rem 0.3rem 0.25rem 0.8rem;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 16px 30px rgba(15, 23, 42, 0.04);
}

.welcome-search svg,
.meta-chip svg,
.favorite-toggle svg,
.search-clear svg {
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.welcome-search svg {
  width: 1rem;
  height: 1rem;
  flex: 0 0 auto;
  stroke: #64748b;
  stroke-width: 1.8;
}

.welcome-search input {
  width: 100%;
  border: 0;
  appearance: none;
  -webkit-appearance: none;
  background: transparent;
  color: #0f172a;
  font: inherit;
  outline: none;
}

.welcome-search input::placeholder {
  color: #94a3b8;
}

.search-clear {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  padding: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #94a3b8;
  cursor: pointer;
}

.search-clear svg {
  width: 0.9rem;
  height: 0.9rem;
  stroke: currentColor;
  stroke-width: 2;
}

.search-result-list {
  display: grid;
  gap: 0.7rem;
}

.search-result-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  width: 100%;
  padding: 0.9rem 1rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: #ffffff;
  text-align: left;
  cursor: pointer;
}

.search-result-item.is-located {
  border-color: rgba(37, 99, 235, 0.36);
  box-shadow: 0 0 0 1px rgba(37, 99, 235, 0.08);
}

.search-result-copy {
  display: grid;
  gap: 0.18rem;
}

.search-result-copy strong {
  color: #0f172a;
  font-size: 0.98rem;
}

.search-result-copy p,
.search-result-category {
  margin: 0;
}

.search-result-category {
  color: #2563eb;
  font-size: 0.78rem;
  font-weight: 700;
}

.search-result-copy p {
  color: #64748b;
  font-size: 0.84rem;
}

.search-result-action {
  color: #1d4ed8;
  font-size: 0.82rem;
  font-weight: 700;
  white-space: nowrap;
}

.welcome-category-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
}

.category-tab {
  min-height: 2.7rem;
  padding: 0.58rem 0.9rem;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(255, 255, 255, 0.86);
  color: #334155;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.category-tab.is-active {
  border-color: rgba(37, 99, 235, 0.26);
  box-shadow: 0 0 0 1px rgba(37, 99, 235, 0.08);
  color: #0f172a;
}

.welcome-grid-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 1rem;
}

.exam-card {
  display: grid;
  gap: 1rem;
  min-height: 236px;
  padding: 1.25rem;
  border-radius: 8px;
  border: 1px solid var(--card-border);
  background: var(--card-gradient);
  box-shadow:
    0 22px 48px rgba(15, 23, 42, 0.07),
    inset 0 1px 0 rgba(255, 255, 255, 0.74);
}

.exam-card.is-active,
.exam-card.is-located {
  border-color: var(--card-accent);
}

.exam-card-main,
.exam-card-meta,
.exam-card-actions {
  position: relative;
  z-index: 1;
}

.exam-card-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 124px;
  gap: 1rem;
  align-items: start;
}

.exam-card-copy {
  display: grid;
  gap: 0.34rem;
}

.exam-category-label {
  color: var(--card-accent-strong);
  font-size: 0.8rem;
  font-weight: 800;
}

.exam-card-copy h3 {
  margin: 0;
  color: var(--card-accent-contrast);
  font-size: 1.4rem;
  font-weight: 900;
  line-height: 1.08;
}

.exam-card-subtitle {
  margin: 0;
  color: #526277;
  font-size: 0.94rem;
  line-height: 1.6;
}

.exam-located-badge {
  display: inline-flex;
  width: fit-content;
  padding: 0.34rem 0.56rem;
  border-radius: 8px;
  border: 1px solid color-mix(in srgb, var(--card-accent) 18%, #dbe3ef 82%);
  background: rgba(255, 255, 255, 0.78);
  color: var(--card-accent-strong);
  font-size: 0.76rem;
  font-weight: 800;
}

.exam-card-art {
  display: grid;
  place-items: center;
  min-height: 108px;
}

.card-illustration {
  width: min(100%, 112px);
  height: auto;
}

.exam-card-meta,
.exam-card-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}

.exam-card-meta {
  padding-top: 0.9rem;
  border-top: 1px solid rgba(226, 232, 240, 0.82);
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.34rem;
  min-height: 1.72rem;
  padding: 0.24rem 0.62rem;
  border-radius: 8px;
  color: #475569;
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid rgba(148, 163, 184, 0.16);
  font-size: 0.76rem;
  font-weight: 700;
}

.meta-chip svg {
  width: 0.95rem;
  height: 0.95rem;
  stroke: var(--card-accent);
  stroke-width: 1.8;
}

.exam-card-actions {
  justify-content: space-between;
}

.favorite-toggle,
.enter-exam-button {
  min-height: 2.4rem;
  border-radius: 8px;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
}

.favorite-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.52rem 0.74rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  background: rgba(255, 255, 255, 0.78);
  color: #334155;
}

.favorite-toggle[aria-pressed='true'] {
  border-color: rgba(37, 99, 235, 0.28);
  color: #1d4ed8;
}

.favorite-toggle svg {
  width: 0.92rem;
  height: 0.92rem;
  stroke: currentColor;
  stroke-width: 1.8;
}

.enter-exam-button {
  padding: 0.52rem 0.92rem;
  border: 1px solid rgba(37, 99, 235, 0.3);
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
}

.welcome-empty {
  display: grid;
  justify-items: center;
  gap: 0.95rem;
  margin: 1rem 0 0;
  text-align: center;
}

.welcome-empty strong,
.welcome-empty p {
  margin: 0;
}

.welcome-empty-art {
  display: grid;
  place-items: center;
  width: 6rem;
  height: 6rem;
  border-radius: 8px;
  background: rgba(248, 250, 252, 0.86);
}

.welcome-empty-art svg {
  width: 4.5rem;
  height: 4.5rem;
}

.welcome-empty strong {
  color: #0f172a;
  font-size: 1.12rem;
  font-weight: 800;
}

.welcome-empty p {
  color: #64748b;
  line-height: 1.72;
}

@media (max-width: 900px) {
  .welcome-header,
  .section-header,
  .quick-group-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .welcome-auth {
    width: 100%;
    justify-content: flex-end;
    flex-wrap: wrap;
  }
}

@media (max-width: 640px) {
  .welcome-view {
    padding: 1rem 0.9rem 1.5rem;
  }

  .welcome-search,
  .search-result-item {
    width: 100%;
  }

  .search-result-item {
    align-items: flex-start;
    flex-direction: column;
  }

  .welcome-grid-cards {
    grid-template-columns: 1fr;
  }

  .exam-card-main {
    grid-template-columns: 1fr;
  }
}
</style>
