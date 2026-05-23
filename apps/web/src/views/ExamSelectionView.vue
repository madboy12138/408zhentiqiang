<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listExamDefinitions } from '@zhentiqiang/frontend-shared/exams'
import {
  listExamWorkspaceCategories,
  requireExamWorkspaceCard
} from '@zhentiqiang/frontend-shared/exams/workspace'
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
const DISPLAY_TABS = Object.freeze([
  { key: 'favorite', label: '我的科目' },
  ...CATEGORY_TABS
])
const activeExamCode = ref('')
const locatedExamCode = ref('')
const searchTerm = ref('')
const redirectTarget = computed(() => resolveExamSelectionRedirectTarget(route.query))
const navigationScopeKey = computed(() => String(userAccount.value || 'guest').trim() || 'guest')
const { favoriteExamCodes, lastVisitedQuestion, toggleFavorite } = useExamNavigationPreferences(navigationScopeKey)
const isFavoriteEnabled = computed(() => isLoggedIn.value)
const visibleFavoriteExamCodes = computed(() => (isFavoriteEnabled.value ? favoriteExamCodes.value : []))
const activeDisplayTab = ref(visibleFavoriteExamCodes.value.length ? 'favorite' : 'major')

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
const favoriteExamSet = computed(() => new Set(visibleFavoriteExamCodes.value))
const normalizedSearchTerm = computed(() => searchTerm.value.trim().toLowerCase())
const searchResults = computed(() => {
  if (!normalizedSearchTerm.value) return []
  return exams.value.filter((exam) => exam.searchText.includes(normalizedSearchTerm.value))
})
const favoriteExams = computed(() =>
  visibleFavoriteExamCodes.value.map((examCode) => examMap.value.get(examCode)).filter(Boolean)
)
const activeDisplayTabMeta = computed(
  () => DISPLAY_TABS.find((item) => item.key === activeDisplayTab.value) || DISPLAY_TABS[0]
)
const activeDisplayExams = computed(() => {
  if (activeDisplayTab.value === 'favorite') return favoriteExams.value
  return exams.value.filter((exam) => exam.categoryKey === activeDisplayTab.value)
})
const examPanelEyebrow = computed(() => (activeDisplayTab.value === 'favorite' ? '常用科目' : '考试列表'))
const examPanelTip = computed(() => '')
const hasLastVisited = computed(() => isLoggedIn.value && Boolean(lastVisitedQuestion.value))
const lastVisitedExam = computed(() => {
  if (!hasLastVisited.value) return null
  return examMap.value.get(lastVisitedQuestion.value.examCode) || null
})
const lastVisitedTitle = computed(() => {
  const item = lastVisitedQuestion.value
  if (!item) return ''
  const examLabel = lastVisitedExam.value?.cardTitle || item.examCode
  return `${examLabel} · ${item.year} 年 第 ${item.questionId} 题`
})

function handleResumeLastVisited() {
  const item = lastVisitedQuestion.value
  if (!item) return
  const query = { exam: item.examCode, year: item.year }
  if (item.questionUid) query.question = item.questionUid
  router.replace({ path: '/practice', query })
}

const emptyState = computed(() => {
  if (activeDisplayTab.value === 'favorite') {
    if (!isFavoriteEnabled.value) {
      return {
        title: '登录后可收藏科目',
        description: '登录后，点击科目卡片右上角 ☆ 即可加入这里。'
      }
    }

    return {
      title: '暂无常用科目',
      description: '点击科目卡片右上角 ☆ 即可加入这里，常用科目会优先展示。'
    }
  }

  return {
    title: '暂无考试',
    description: '试试其他分类'
  }
})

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

function handleDisplayTabChange(tabKey) {
  activeDisplayTab.value = tabKey
  if (tabKey === 'favorite') return
  const locatedExam = examMap.value.get(locatedExamCode.value)
  if (!locatedExam || locatedExam.categoryKey !== tabKey) {
    locatedExamCode.value = ''
  }
}

function handleLocateExam(exam) {
  activeDisplayTab.value = exam.categoryKey
  locatedExamCode.value = exam.code
}

function handleToggleFavorite(examCode) {
  if (!isFavoriteEnabled.value) {
    openLoginDialog()
    return
  }
  toggleFavorite(examCode)
}

function getFavoriteToggleLabel(examCode) {
  if (!isFavoriteEnabled.value) return '登录后收藏'
  if (!favoriteExamSet.value.has(examCode)) return '收藏'
  return activeDisplayTab.value === 'favorite' ? '取消收藏' : '已收藏'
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
          <strong>zhentiqiang</strong>
          <span>选择科目</span>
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
          <h1>选择考试科目</h1>
          </div>

        <div class="welcome-controls">
          <label class="welcome-search">
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <circle cx="9" cy="9" r="5.5" />
              <path d="M13.2 13.2 17 17" />
            </svg>
            <input v-model="searchTerm" type="search" placeholder="搜索科目代码、名称或别名" />
            <button v-if="searchTerm" type="button" class="search-clear" aria-label="清空搜索" @click="clearSearch">
              <svg viewBox="0 0 20 20" aria-hidden="true">
                <path d="M6 6 14 14M14 6 6 14" />
              </svg>
            </button>
          </label>

          <section class="category-panel" aria-label="考试分类">
            <div class="category-panel-header">
              <span class="category-panel-label">分类</span>
              <nav class="welcome-category-tabs" aria-label="分类">
                <button
                  v-for="tab in DISPLAY_TABS"
                  :key="tab.key"
                  type="button"
                  class="category-tab"
                  :class="{ 'is-active': activeDisplayTab === tab.key }"
                  :aria-pressed="activeDisplayTab === tab.key"
                  @click="handleDisplayTabChange(tab.key)"
                >
                  {{ tab.label }}
                </button>
              </nav>
            </div>
          </section>
        </div>
      </section>

      <section v-if="searchResults.length" class="search-panel" aria-live="polite">
        <header class="section-header">
          <div>
            <p class="section-eyebrow">搜索结果</p>
            <h2>找到科目</h2>
          </div>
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
              <strong>{{ exam.cardTitle }}</strong>
              <p>{{ exam.cardSubtitle }}</p>
            </div>
            <span class="search-result-action">{{ isExamLocated(exam.code) ? '当前分类' : '查看分类' }}</span>
          </button>
        </div>
      </section>

      <section class="exam-panel">
        <header class="section-header section-header-light">
          <div>
            <p class="section-eyebrow">{{ examPanelEyebrow }}</p>
            <h2>{{ activeDisplayTabMeta.label }}</h2>
          </div>
          </header>

        <button
          v-if="hasLastVisited"
          type="button"
          class="resume-card"
          @click="handleResumeLastVisited"
        >
          <span class="resume-eyebrow">继续上次</span>
          <span class="resume-label">{{ lastVisitedTitle }}</span>
          <span class="resume-action">回到这道题 →</span>
        </button>

        <div v-if="activeDisplayExams.length" class="welcome-grid-cards">
          <article
            v-for="exam in activeDisplayExams"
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
                <span v-if="isExamLocated(exam.code)" class="exam-located-badge">当前分类</span>
              </div>

              <div class="exam-card-art" :class="`tone-${exam.accentTone}`" aria-hidden="true">
                <ExamWorkspaceIllustration
                  :icon-key="exam.iconKey"
                  :id-prefix="`workspace-card-${exam.code}`"
                  class="card-illustration"
                />
              </div>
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
                {{ getFavoriteToggleLabel(exam.code) }}
              </button>
              <button type="button" class="enter-exam-button" @click="handleEnterExam(exam.code)">
                进入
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
          <strong>{{ emptyState.title }}</strong>
          <p v-if="emptyState.description">{{ emptyState.description }}</p>
        </section>
      </section>
    </main>
  </section>
</template>

<style scoped>
.resume-card {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 14px;
  width: 100%;
  margin-bottom: 16px;
  padding: 14px 18px;
  border-radius: 14px;
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.92) 0%, rgba(219, 234, 254, 0.78) 100%);
  border: 1px solid rgba(59, 130, 246, 0.28);
  color: #1e40af;
  cursor: pointer;
  transition: all 0.18s ease;
  text-align: left;
  font: inherit;
  box-shadow: 0 6px 18px rgba(37, 99, 235, 0.12);
}

.resume-card:hover {
  transform: translateY(-1px);
  border-color: rgba(37, 99, 235, 0.55);
  box-shadow: 0 10px 24px rgba(37, 99, 235, 0.18);
}

.resume-eyebrow {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.14);
  color: #1d4ed8;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.resume-label {
  font-size: 0.95rem;
  font-weight: 700;
  color: #0f172a;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.resume-action {
  font-size: 0.82rem;
  font-weight: 700;
  color: #1d4ed8;
}

.welcome-view {
  position: relative;
  min-height: 100vh;
  min-height: 100dvh;
  overflow: hidden;
  padding: 1.2rem clamp(1rem, 2.8vw, 2rem) 2rem;
  background: var(--bg-primary);
  background-image: radial-gradient(circle at top right, rgba(96, 165, 250, 0.1), transparent 40%),
                    radial-gradient(circle at bottom left, rgba(59, 130, 246, 0.08), transparent 40%);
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
    linear-gradient(rgba(148, 163, 184, 0.08) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.08) 1px, transparent 1px);
  background-size: 32px 32px;
  mask-image: linear-gradient(180deg, rgba(15, 23, 42, 0.28) 0%, rgba(15, 23, 42, 0.05) 42%, transparent 86%);
}

.welcome-grid-secondary {
  background-size: 128px 128px;
  opacity: 0.25;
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
  min-width: 3.2rem;
  height: 3.2rem;
  border-radius: 12px;
  background: var(--glass-panel);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-glass);
  color: var(--card-accent);
  font-family: 'Fira Code', 'Courier New', Consolas, Monaco, monospace;
  font-size: 1rem;
  font-weight: 800;
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

.brand-copy {
  display: grid;
  gap: 0.18rem;
}

.brand-copy strong {
  color: var(--text-main);
  font-size: 1.1rem;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.brand-copy span {
  color: var(--text-muted);
  font-size: 0.78rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}

.welcome-auth {
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
}

.auth-button,
.auth-profile {
  min-height: 2.8rem;
  border-radius: 10px;
  border: 1px solid var(--glass-border);
  background: var(--glass-panel);
  color: var(--text-main);
  font-size: 0.92rem;
  font-weight: 700;
  box-shadow: var(--shadow-glass);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  cursor: pointer;
  transition: var(--transition-base);
}

.auth-button {
  padding: 0.62rem 1.1rem;
}

.auth-button:hover,
.auth-profile:hover {
  transform: translateY(-2px);
  border-color: rgba(59, 130, 246, 0.3);
  box-shadow: 0 14px 28px rgba(59, 130, 246, 0.1);
}

.auth-button-primary {
  border: none;
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-accent-strong) 100%);
  color: #ffffff;
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.25);
}

.auth-button-primary:hover {
  background: linear-gradient(135deg, var(--card-illustration-end) 0%, var(--card-accent) 100%);
  box-shadow: 0 12px 28px rgba(59, 130, 246, 0.35);
  border: none;
}

.auth-profile {
  display: inline-flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.4rem 0.9rem 0.4rem 0.45rem;
}

.auth-avatar {
  width: 2rem;
  height: 2rem;
  border-radius: 999px;
  object-fit: cover;
  background: var(--bg-secondary);
  border: 2px solid #ffffff;
}

.welcome-main {
  width: min(1320px, 100%);
  margin: 0 auto;
  display: grid;
  gap: 2.5rem;
  padding: clamp(2.5rem, 8vh, 5rem) 0 1rem;
}

.welcome-hero {
  display: grid;
  gap: 1.5rem;
}

.welcome-copy {
  display: grid;
  gap: 0.6rem;
  max-width: 48rem;
  justify-items: center;
  text-align: center;
  margin: 0 auto;
  animation: fadeInDown 0.6s ease-out forwards;
}

@keyframes fadeInDown {
  0% { opacity: 0; transform: translateY(-20px); }
  100% { opacity: 1; transform: translateY(0); }
}

.welcome-eyebrow {
  color: var(--card-accent);
  font-size: 0.9rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.welcome-copy h1 {
  font-size: clamp(3rem, 5vw, 4.5rem);
  font-weight: 900;
  line-height: 1.2;
  letter-spacing: -0.02em;
  background: linear-gradient(
    to right,
    var(--text-main) 20%,
    var(--card-accent) 50%,
    var(--text-main) 80%
  );
  background-size: 200% auto;
  color: transparent;
  -webkit-background-clip: text;
  background-clip: text;
  animation: textShine 6s linear infinite;
  margin: 0;
  padding-bottom: 0.1em; /* Prevent clipping of descenders */
  position: relative;
  filter: drop-shadow(0 8px 16px rgba(59, 130, 246, 0.15));
}

@keyframes textShine {
  to {
    background-position: 200% center;
  }
}

.welcome-copy p {
  color: var(--text-muted);
  font-size: clamp(1.05rem, 1.5vw, 1.15rem);
  line-height: 1.6;
}

.welcome-controls {
  display: grid;
  justify-items: center;
  gap: 24px;
}

.welcome-search {
  display: inline-flex;
  align-items: center;
  gap: 0.8rem;
  min-height: 48px;
  width: min(100%, 360px);
  padding: 0.35rem 0.5rem 0.35rem 1.2rem;
  border-radius: 16px;
  border: 1px solid var(--glass-border);
  background: var(--glass-panel);
  box-shadow: var(--shadow-glass);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  transition: var(--transition-base);
}

.welcome-search:focus-within {
  border-color: var(--card-accent);
  box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.1), var(--shadow-glass);
  transform: translateY(-1px);
}

.welcome-search svg,
.favorite-toggle svg,
.search-clear svg {
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.welcome-search svg {
  width: 1.2rem;
  height: 1.2rem;
  flex: 0 0 auto;
  stroke: var(--text-muted);
  stroke-width: 2;
}

.welcome-search input {
  width: 100%;
  border: 0;
  background: transparent;
  color: var(--text-main);
  font-size: 0.96rem;
  font-weight: 500;
  outline: none;
}

.welcome-search input::placeholder {
  color: #94a3b8;
  font-weight: 400;
}

.welcome-search input::-webkit-search-cancel-button {
  -webkit-appearance: none;
  appearance: none;
  display: none;
}

.search-clear {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2.2rem;
  height: 2.2rem;
  padding: 0;
  border: 0;
  border-radius: 10px;
  background: var(--bg-secondary);
  color: var(--text-muted);
  cursor: pointer;
  transition: var(--transition-base);
}

.search-clear:hover {
  background: #e2e8f0;
  color: var(--text-main);
}

.search-clear svg {
  width: 1rem;
  height: 1rem;
  stroke: currentColor;
  stroke-width: 2.2;
}

.category-panel,
.exam-panel {
  padding: 0;
  border: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  backdrop-filter: none;
}

.exam-panel {
  gap: 1.5rem;
  margin-top: 48px;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.section-header h2 {
  color: var(--text-main);
  font-size: 18px;
  font-weight: 700;
}

.section-eyebrow {
  color: var(--text-muted);
  font-size: 14px;
  font-weight: 600;
  text-transform: uppercase;
}

.section-tip {
  color: var(--text-muted);
  font-size: 13px;
  font-weight: 500;
}

.category-tab {
  min-height: 40px;
  padding: 0 20px;
  border-radius: 12px;
  border: 0;
  background: transparent;
  color: var(--text-muted);
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: var(--transition-base);
}

.category-tab:hover {
  background: rgba(241, 245, 249, 0.8);
  color: var(--text-main);
}

.category-tab.is-active {
  background: #ffffff;
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06);
  color: var(--card-accent);
}

.welcome-category-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  justify-content: center;
  padding: 6px;
  border-radius: 16px;
  background: var(--glass-panel);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-glass);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
}

.category-panel-label {
  display: none;
}

.search-panel {
  padding: 1.5rem;
  border: 1px solid var(--glass-border);
  border-radius: 16px;
  background: var(--glass-panel);
  box-shadow: var(--shadow-glass);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  animation: fadeIn 0.4s ease-out;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.search-result-list {
  display: grid;
  gap: 0.9rem;
  margin-top: 1rem;
}

.search-result-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  width: 100%;
  padding: 1.1rem 1.4rem;
  border: 1px solid var(--glass-border);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.9);
  text-align: left;
  cursor: pointer;
  transition: var(--transition-base);
}

.search-result-item:hover {
  transform: translateX(4px);
  border-color: rgba(59, 130, 246, 0.3);
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.08);
}

.search-result-item.is-located {
  border-color: var(--card-accent);
  background: linear-gradient(to right, rgba(255,255,255,0.9), rgba(239,246,255,0.6));
}

.search-result-copy strong {
  color: var(--text-main);
  font-size: 1.05rem;
  font-weight: 700;
}

.search-result-copy p {
  margin: 0;
  color: var(--text-muted);
  font-size: 0.9rem;
}

.search-result-action {
  color: var(--card-accent);
  font-size: 0.88rem;
  font-weight: 700;
}

.welcome-grid-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 1.4rem;
}

.exam-card {
  display: grid;
  gap: 1rem;
  min-height: 240px;
  padding: 1.75rem;
  border-radius: 20px;
  border: 1px solid var(--glass-border);
  background: var(--glass-panel);
  box-shadow: var(--shadow-glass);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  transition: var(--transition-base);
}

.exam-card:hover {
  transform: translateY(-4px) scale(1.01);
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.08), 0 0 0 1px rgba(255,255,255,0.5) inset;
}

.exam-card.is-active,
.exam-card.is-located {
  border-color: var(--card-accent);
  background: linear-gradient(135deg, rgba(255,255,255,0.96) 0%, rgba(239,246,255,0.8) 100%);
}

.exam-card-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 110px;
  gap: 1rem;
  align-items: start;
  position: relative;
  z-index: 1;
}

.exam-category-label {
  color: var(--card-accent);
  font-size: 0.84rem;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.exam-card-copy h3 {
  margin: 0;
  color: var(--text-main);
  font-size: 1.5rem;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.exam-card-subtitle {
  margin: 0;
  color: var(--text-muted);
  font-size: 0.95rem;
  line-height: 1.5;
}

.exam-located-badge {
  display: inline-flex;
  width: fit-content;
  padding: 0.35rem 0.65rem;
  border-radius: 8px;
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent);
  font-size: 0.8rem;
  font-weight: 700;
}

.exam-card-art {
  display: grid;
  place-items: center;
  min-height: 108px;
  animation: float 6s ease-in-out infinite;
}

@keyframes float {
  0% { transform: translateY(0px); }
  50% { transform: translateY(-8px); }
  100% { transform: translateY(0px); }
}

.card-illustration {
  width: min(100%, 110px);
  height: auto;
  filter: drop-shadow(0 10px 15px rgba(0,0,0,0.05));
}

.exam-card-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-top: auto;
  padding-top: 1rem;
  border-top: 1px solid rgba(148, 163, 184, 0.15);
}

.favorite-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0.4rem 0.6rem;
  border-radius: 8px;
  background: transparent;
  border: none;
  color: var(--text-muted);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: var(--transition-base);
}

.favorite-toggle:hover {
  background: rgba(241, 245, 249, 0.8);
  color: var(--card-accent);
}

.favorite-toggle[aria-pressed='true'] {
  color: var(--card-accent);
}

.favorite-toggle svg {
  width: 16px;
  height: 16px;
  stroke: currentColor;
  stroke-width: 2.2;
}

.enter-exam-button {
  min-height: 38px;
  padding: 0 20px;
  border: 0;
  border-radius: 10px;
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-accent-strong) 100%);
  color: #ffffff;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 4px 14px rgba(59, 130, 246, 0.25);
  transition: var(--transition-base);
}

.enter-exam-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(59, 130, 246, 0.35);
  background: linear-gradient(135deg, var(--card-illustration-end) 0%, var(--card-accent) 100%);
}

.welcome-empty {
  display: grid;
  justify-items: center;
  gap: 1.2rem;
  margin: 3rem 0;
  text-align: center;
  padding: 3rem;
  border-radius: 20px;
  background: var(--glass-panel);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-glass);
}

.welcome-empty-art {
  display: grid;
  place-items: center;
  width: 80px;
  height: 80px;
  border-radius: 20px;
  background: rgba(248, 250, 252, 0.8);
  box-shadow: inset 0 2px 4px rgba(255,255,255,0.8);
}

.welcome-empty strong {
  color: var(--text-main);
  font-size: 1.25rem;
  font-weight: 800;
}

.welcome-empty p {
  color: var(--text-muted);
  font-size: 1rem;
}

@media (max-width: 900px) {
  .welcome-header,
  .section-header {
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
    padding: 1.5rem 1rem 2rem;
  }
  .welcome-search,
  .search-result-item {
    width: 100%;
  }
  .search-result-item {
    align-items: flex-start;
    flex-direction: column;
  }
  .exam-card-main {
    grid-template-columns: 1fr;
  }
  .enter-exam-button {
    width: 100%;
    justify-content: center;
  }
}
</style>
