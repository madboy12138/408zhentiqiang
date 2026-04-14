<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'
import { useAuth } from '../composables/useAuth'
import {
  buildRedirectLocationWithExam,
  resolveExamSelectionRedirectTarget
} from '../router/examRouteContext'

const route = useRoute()
const router = useRouter()
const {
  isLoggedIn,
  userName,
  userAvatar,
  openLoginDialog,
  openRegisterDialog,
  openAvatarDialog,
  logout
} = useAuth()

const MAX_VISIBLE_SECTIONS = 3
const activeExamCode = ref('')
const activeCategory = ref('all')
const searchTerm = ref('')

const ACCENT_STYLES = {
  blue: {
    accent: '#2563eb',
    accentSoft: '#dbeafe',
    accentMuted: '#eff6ff',
    accentStrong: '#1d4ed8',
    accentContrast: '#0f172a',
    border: 'rgba(37, 99, 235, 0.18)',
    glow: 'rgba(37, 99, 235, 0.12)',
    illustrationStart: '#60a5fa',
    illustrationEnd: '#2563eb',
    illustrationAlt: '#38bdf8',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(244, 249, 255, 0.98) 100%)'
  },
  indigo: {
    accent: '#5b5bd6',
    accentSoft: '#e5e7ff',
    accentMuted: '#f5f3ff',
    accentStrong: '#4338ca',
    accentContrast: '#0f172a',
    border: 'rgba(91, 91, 214, 0.2)',
    glow: 'rgba(91, 91, 214, 0.14)',
    illustrationStart: '#818cf8',
    illustrationEnd: '#5b5bd6',
    illustrationAlt: '#a855f7',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(246, 244, 255, 0.98) 100%)'
  },
  teal: {
    accent: '#0f9f8f',
    accentSoft: '#ccfbf1',
    accentMuted: '#f0fdfa',
    accentStrong: '#0f766e',
    accentContrast: '#0f172a',
    border: 'rgba(15, 159, 143, 0.2)',
    glow: 'rgba(13, 148, 136, 0.14)',
    illustrationStart: '#2dd4bf',
    illustrationEnd: '#0f9f8f',
    illustrationAlt: '#34d399',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(241, 253, 250, 0.98) 100%)'
  },
  orange: {
    accent: '#ea580c',
    accentSoft: '#ffedd5',
    accentMuted: '#fff7ed',
    accentStrong: '#c2410c',
    accentContrast: '#0f172a',
    border: 'rgba(234, 88, 12, 0.2)',
    glow: 'rgba(234, 88, 12, 0.13)',
    illustrationStart: '#fb923c',
    illustrationEnd: '#ea580c',
    illustrationAlt: '#ef4444',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(255, 246, 238, 0.98) 100%)'
  }
}

function createSearchText(exam) {
  return [
    exam.code,
    exam.name,
    exam.workspaceCard.title,
    exam.workspaceCard.subtitle,
    ...(exam.workspaceCard.searchAliases || [])
  ]
    .join(' ')
    .toLowerCase()
}

const exams = computed(() =>
  listExamDefinitions().map((exam) => {
    const accent = ACCENT_STYLES[exam.workspaceCard.accentTone] || ACCENT_STYLES.blue
    const visibleSections = exam.sections.slice(0, MAX_VISIBLE_SECTIONS)
    const hiddenSectionCount = Math.max(exam.sections.length - visibleSections.length, 0)

    return {
      ...exam,
      cardTitle: exam.workspaceCard.title,
      cardSubtitle: exam.workspaceCard.subtitle,
      iconKey: exam.workspaceCard.iconKey,
      accentTone: exam.workspaceCard.accentTone,
      categoryKey: exam.workspaceCard.categoryKey,
      categoryLabel: exam.workspaceCard.categoryLabel,
      searchText: createSearchText(exam),
      visibleSections,
      hiddenSectionCount,
      accentStyle: {
        '--card-accent': accent.accent,
        '--card-accent-soft': accent.accentSoft,
        '--card-accent-muted': accent.accentMuted,
        '--card-accent-strong': accent.accentStrong,
        '--card-accent-contrast': accent.accentContrast,
        '--card-border': accent.border,
        '--card-glow': accent.glow,
        '--card-gradient': accent.gradient,
        '--card-illustration-start': accent.illustrationStart,
        '--card-illustration-end': accent.illustrationEnd,
        '--card-illustration-alt': accent.illustrationAlt
      }
    }
  })
)

const categoryTabs = computed(() => {
  const seen = new Set()
  const items = [
    {
      key: 'all',
      label: '全部'
    }
  ]

  exams.value.forEach((exam) => {
    if (seen.has(exam.categoryKey)) return
    seen.add(exam.categoryKey)
    items.push({
      key: exam.categoryKey,
      label: exam.categoryLabel
    })
  })

  return items
})

const normalizedSearchTerm = computed(() => searchTerm.value.trim().toLowerCase())
const filteredExams = computed(() =>
  exams.value.filter((exam) => {
    const matchesCategory = activeCategory.value === 'all' || exam.categoryKey === activeCategory.value
    const matchesSearch = !normalizedSearchTerm.value || exam.searchText.includes(normalizedSearchTerm.value)
    return matchesCategory && matchesSearch
  })
)
const redirectTarget = computed(() => resolveExamSelectionRedirectTarget(route.query))

let navigationTimer = 0

function clearNavigationTimer() {
  if (navigationTimer) {
    window.clearTimeout(navigationTimer)
    navigationTimer = 0
  }
}

function handleSelectExam(examCode) {
  if (activeExamCode.value) return
  activeExamCode.value = examCode
  clearNavigationTimer()
  navigationTimer = window.setTimeout(() => {
    router.replace(buildRedirectLocationWithExam(redirectTarget.value, examCode))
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

function handleCategoryChange(categoryKey) {
  activeCategory.value = categoryKey
}

function clearSearch() {
  searchTerm.value = ''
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
          <p class="welcome-eyebrow">统一科目入口</p>
          <h1>选择你的专属备考阵地</h1>
          <p>每门考试独立分域，进来就能直接进入对应题库、模考与复盘工作区。</p>
        </div>

        <div class="welcome-controls">
          <nav class="welcome-category-tabs" aria-label="考试分类">
            <button
              v-for="tab in categoryTabs"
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

          <label class="welcome-search">
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <circle cx="9" cy="9" r="5.5" />
              <path d="M13.2 13.2 17 17" />
            </svg>
            <input v-model="searchTerm" type="search" placeholder="搜索科目代码或名称" />
            <button v-if="searchTerm" type="button" class="search-clear" aria-label="清空搜索" @click="clearSearch">
              <svg viewBox="0 0 20 20" aria-hidden="true">
                <path d="M6 6 14 14M14 6 6 14" />
              </svg>
            </button>
          </label>
        </div>
      </section>

      <TransitionGroup
        v-if="filteredExams.length"
        tag="div"
        class="welcome-grid-cards"
        name="list"
        appear
      >
        <button
          v-for="exam in filteredExams"
          :key="exam.code"
          type="button"
          class="exam-card"
          :class="{
            'is-active': activeExamCode === exam.code,
            'is-dimmed': activeExamCode && activeExamCode !== exam.code
          }"
          :style="exam.accentStyle"
          @click="handleSelectExam(exam.code)"
        >
          <div class="exam-card-main">
            <div class="exam-card-copy">
              <span class="exam-category-label">{{ exam.categoryLabel }}</span>
              <h2>{{ exam.cardTitle }}</h2>
              <p class="exam-card-subtitle">{{ exam.cardSubtitle }}</p>

              <div class="exam-section-pills">
                <span v-for="section in exam.visibleSections" :key="section.code" class="section-pill">
                  {{ section.label }}
                </span>
                <span v-if="exam.hiddenSectionCount" class="section-pill section-pill-more">
                  +{{ exam.hiddenSectionCount }}
                </span>
              </div>
            </div>

            <div class="exam-card-art" :class="`tone-${exam.accentTone}`" aria-hidden="true">
              <svg v-if="exam.iconKey === 'cpu-core'" viewBox="0 0 160 120" class="card-illustration">
                <defs>
                  <linearGradient :id="`cpuStroke-${exam.code}`" x1="12%" x2="88%" y1="18%" y2="86%">
                    <stop offset="0%" stop-color="var(--card-illustration-start)" />
                    <stop offset="100%" stop-color="var(--card-illustration-end)" />
                  </linearGradient>
                </defs>
                <rect
                  x="44"
                  y="22"
                  width="72"
                  height="72"
                  rx="18"
                  fill="rgba(255,255,255,0.82)"
                  :stroke="`url(#cpuStroke-${exam.code})`"
                  stroke-width="5"
                />
                <rect
                  x="61"
                  y="39"
                  width="38"
                  height="38"
                  rx="11"
                  fill="rgba(96,165,250,0.12)"
                  :stroke="`url(#cpuStroke-${exam.code})`"
                  stroke-width="4"
                />
                <path
                  d="M54 15v16M72 12v16M88 12v16M106 15v16M54 87v18M72 90v18M88 90v18M106 87v18M36 31h16M36 49h16M36 67h16M36 85h16M108 31h16M108 49h16M108 67h16M108 85h16"
                  :stroke="`url(#cpuStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-width="4.2"
                />
                <path
                  d="M68 58h24M80 46v24"
                  stroke="var(--card-illustration-alt)"
                  stroke-linecap="round"
                  stroke-width="4.6"
                />
              </svg>

              <svg v-else-if="exam.iconKey === 'finance-graph'" viewBox="0 0 160 120" class="card-illustration">
                <defs>
                  <linearGradient :id="`financeStroke-${exam.code}`" x1="14%" x2="86%" y1="16%" y2="90%">
                    <stop offset="0%" stop-color="var(--card-illustration-start)" />
                    <stop offset="100%" stop-color="var(--card-illustration-end)" />
                  </linearGradient>
                </defs>
                <path
                  d="M34 88h92"
                  :stroke="`url(#financeStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-width="5"
                />
                <path
                  d="M44 78 66 58l18 12 26-28 18 8"
                  fill="none"
                  :stroke="`url(#financeStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="6"
                />
                <circle cx="44" cy="78" r="6" fill="var(--card-illustration-alt)" />
                <circle cx="66" cy="58" r="6" fill="var(--card-illustration-start)" />
                <circle cx="84" cy="70" r="6" fill="var(--card-illustration-alt)" />
                <circle cx="110" cy="42" r="6" fill="var(--card-illustration-end)" />
                <circle cx="128" cy="50" r="6" fill="var(--card-illustration-start)" />
                <path
                  d="M113 28h22v22"
                  :stroke="`url(#financeStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="4.8"
                />
              </svg>

              <svg v-else-if="exam.iconKey === 'book-sprout'" viewBox="0 0 160 120" class="card-illustration">
                <defs>
                  <linearGradient :id="`bookStroke-${exam.code}`" x1="14%" x2="86%" y1="16%" y2="90%">
                    <stop offset="0%" stop-color="var(--card-illustration-start)" />
                    <stop offset="100%" stop-color="var(--card-illustration-end)" />
                  </linearGradient>
                </defs>
                <path
                  d="M48 88V40c0-8 6-14 14-14h50v52H64c-6.6 0-12 5.4-12 12Z"
                  fill="rgba(255,255,255,0.82)"
                  :stroke="`url(#bookStroke-${exam.code})`"
                  stroke-linejoin="round"
                  stroke-width="5"
                />
                <path
                  d="M80 26c0-10 9-18 20-18-1 9-6 15-14 19"
                  fill="none"
                  stroke="var(--card-illustration-alt)"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="4.8"
                />
                <path
                  d="M80 26c0-10-9-18-20-18 1 9 6 15 14 19"
                  fill="none"
                  :stroke="`url(#bookStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="4.8"
                />
                <path
                  d="M80 26v30"
                  :stroke="`url(#bookStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-width="4.6"
                />
                <path
                  d="M64 42h34M64 56h26"
                  :stroke="`url(#bookStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-width="4"
                />
              </svg>

              <svg v-else viewBox="0 0 160 120" class="card-illustration">
                <defs>
                  <linearGradient :id="`targetStroke-${exam.code}`" x1="12%" x2="88%" y1="16%" y2="90%">
                    <stop offset="0%" stop-color="var(--card-illustration-start)" />
                    <stop offset="100%" stop-color="var(--card-illustration-end)" />
                  </linearGradient>
                </defs>
                <circle
                  cx="82"
                  cy="58"
                  r="32"
                  fill="rgba(255,255,255,0.82)"
                  :stroke="`url(#targetStroke-${exam.code})`"
                  stroke-width="5"
                />
                <circle cx="82" cy="58" r="20" fill="none" :stroke="`url(#targetStroke-${exam.code})`" stroke-width="5" />
                <circle cx="82" cy="58" r="8" fill="var(--card-illustration-alt)" />
                <path
                  d="M82 58 120 30"
                  :stroke="`url(#targetStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-width="5"
                />
                <path
                  d="M112 30h18v18"
                  :stroke="`url(#targetStroke-${exam.code})`"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="4.8"
                />
                <path
                  d="M36 88h20M66 88h12M36 74h32"
                  stroke="var(--card-illustration-alt)"
                  stroke-linecap="round"
                  stroke-width="4.8"
                />
              </svg>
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
        </button>
      </TransitionGroup>

      <Transition v-else name="welcome-empty-fade" appear>
        <section class="welcome-empty" aria-live="polite">
          <div class="welcome-empty-art" aria-hidden="true">
            <svg viewBox="0 0 120 120">
              <defs>
                <linearGradient id="emptyTone" x1="20%" x2="80%" y1="12%" y2="90%">
                  <stop offset="0%" stop-color="#cbd5e1" />
                  <stop offset="100%" stop-color="#94a3b8" />
                </linearGradient>
              </defs>
              <circle cx="60" cy="60" r="38" fill="rgba(226, 232, 240, 0.26)" />
              <circle cx="60" cy="60" r="27" fill="rgba(255, 255, 255, 0.34)" />
              <path
                d="M70 43a20 20 0 1 1-14.1 5.9"
                fill="none"
                stroke="url(#emptyTone)"
                stroke-linecap="round"
                stroke-width="5"
              />
              <path d="M75 77 92 94" stroke="url(#emptyTone)" stroke-linecap="round" stroke-width="5" />
              <path
                d="M58 49c0-5.1 4.1-9.2 9.2-9.2 4.7 0 8.6 3.5 9.1 8-.1 5.2-4.8 7.1-7.5 9.4-1.9 1.6-2.8 3.2-2.8 5.8"
                fill="none"
                stroke="url(#emptyTone)"
                stroke-linecap="round"
                stroke-linejoin="round"
                stroke-width="4.2"
              />
              <circle cx="67.2" cy="70.5" r="2.9" fill="rgba(148, 163, 184, 0.94)" />
            </svg>
          </div>
          <strong>暂无匹配科目</strong>
          <p>题库正在快马加鞭建设中，试试其他分类或搜索词。</p>
        </section>
      </Transition>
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

.auth-button-secondary {
  background: rgba(255, 255, 255, 0.88);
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
  gap: 1.6rem;
  padding: clamp(2rem, 7vh, 4rem) 0 0.8rem;
}

.welcome-hero {
  display: grid;
  gap: 1.25rem;
  justify-items: center;
}

.welcome-copy {
  display: grid;
  gap: 0.9rem;
  max-width: 46rem;
  justify-items: center;
  text-align: center;
  animation: fade-lift 180ms ease-out both;
}

.welcome-copy h1,
.welcome-copy p,
.welcome-copy .welcome-eyebrow {
  margin: 0;
}

.welcome-eyebrow {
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
  text-wrap: balance;
}

.welcome-copy p {
  color: #526277;
  font-size: clamp(1rem, 1.4vw, 1.08rem);
  line-height: 1.72;
}

.welcome-controls {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 1rem;
  flex-wrap: wrap;
  width: 100%;
}

.welcome-category-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  justify-content: center;
}

.category-tab,
.search-clear {
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(255, 255, 255, 0.86);
  color: #334155;
  font-size: 0.9rem;
  font-weight: 700;
}

.category-tab {
  min-height: 2.7rem;
  padding: 0.58rem 0.9rem;
  cursor: pointer;
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    color 0.18s ease,
    transform 0.18s ease;
}

.category-tab:hover {
  transform: translateY(-1px);
  border-color: rgba(37, 99, 235, 0.24);
}

.category-tab.is-active {
  border-color: rgba(37, 99, 235, 0.26);
  box-shadow: 0 0 0 1px rgba(37, 99, 235, 0.08);
  color: #0f172a;
}

.welcome-search {
  display: inline-flex;
  align-items: center;
  gap: 0.7rem;
  min-height: 2.85rem;
  width: min(100%, 24rem);
  padding: 0.25rem 0.3rem 0.25rem 0.8rem;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 16px 30px rgba(15, 23, 42, 0.04);
}

.welcome-search svg {
  width: 1rem;
  height: 1rem;
  flex: 0 0 auto;
  stroke: #64748b;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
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

.welcome-search input::-webkit-search-decoration,
.welcome-search input::-webkit-search-cancel-button,
.welcome-search input::-webkit-search-results-button,
.welcome-search input::-webkit-search-results-decoration {
  -webkit-appearance: none;
  appearance: none;
  display: none;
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
  border-radius: 999px;
  background: transparent;
  color: #94a3b8;
  cursor: pointer;
  transition:
    color 0.18s ease,
    background-color 0.18s ease;
}

.search-clear svg {
  width: 0.9rem;
  height: 0.9rem;
  stroke: currentColor;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 2;
}

.welcome-grid-cards {
  position: relative;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(360px, 360px));
  justify-content: start;
  gap: 1.1rem;
  width: 100%;
}

.exam-card {
  position: relative;
  display: grid;
  gap: 1rem;
  width: min(100%, 360px);
  max-width: 360px;
  min-height: 236px;
  padding: 1.25rem 1.25rem 1.08rem;
  border-radius: 8px;
  border: 1px solid var(--card-border);
  background: var(--card-gradient);
  box-shadow:
    0 22px 48px rgba(15, 23, 42, 0.07),
    inset 0 1px 0 rgba(255, 255, 255, 0.74);
  text-align: left;
  cursor: pointer;
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    border-color 0.18s ease,
    opacity 0.18s ease;
  overflow: hidden;
}

.exam-card::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    linear-gradient(135deg, rgba(255, 255, 255, 0.3) 0%, transparent 52%),
    linear-gradient(180deg, transparent 0%, rgba(255, 255, 255, 0.12) 100%);
  pointer-events: none;
}

.exam-card:focus-visible {
  outline: none;
  border-color: var(--card-accent);
  box-shadow:
    0 0 0 3px color-mix(in srgb, var(--card-accent) 18%, #ffffff 82%),
    0 24px 56px rgba(15, 23, 42, 0.1);
}

.exam-card.is-active {
  transform: scale(0.99);
  border-color: var(--card-accent);
}

.exam-card.is-dimmed {
  opacity: 0.56;
}

.exam-card-main,
.exam-card-meta {
  position: relative;
  z-index: 1;
}

.exam-card-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 144px;
  gap: 1.1rem;
  align-items: start;
}

.exam-card-copy {
  min-width: 0;
  display: grid;
  align-content: start;
}

.exam-category-label {
  color: var(--card-accent-strong);
  font-size: 0.8rem;
  font-weight: 800;
  line-height: 1.2;
}

.exam-card-copy h2,
.exam-card-subtitle {
  margin: 0;
}

.exam-card-copy h2 {
  margin-top: 0.28rem;
  color: var(--card-accent-contrast);
  font-size: 1.54rem;
  font-weight: 900;
  line-height: 1.08;
  overflow-wrap: anywhere;
}

.exam-card-subtitle {
  margin-top: 0.42rem;
  color: #526277;
  font-size: 0.94rem;
  line-height: 1.6;
}

.exam-section-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.46rem;
  margin-top: 0.95rem;
}

.section-pill,
.meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.34rem;
  min-height: 1.72rem;
  border-radius: 8px;
  font-size: 0.76rem;
  font-weight: 700;
  white-space: nowrap;
}

.section-pill {
  padding: 0.2rem 0.54rem;
  border: 1px solid color-mix(in srgb, var(--card-accent) 16%, #dbe3ef 84%);
  background: rgba(255, 255, 255, 0.72);
  color: #334155;
}

.section-pill-more {
  color: var(--card-accent-strong);
  background: var(--card-accent-muted);
}

.exam-card-art {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 138px;
  align-self: stretch;
}

.exam-card-art::before {
  content: '';
  position: absolute;
  left: 50%;
  top: 50%;
  width: 118px;
  height: 92px;
  transform: translate(-50%, -50%);
  border-radius: 999px;
  background:
    radial-gradient(
      circle at 50% 50%,
      color-mix(in srgb, var(--card-accent) 18%, #ffffff 82%) 0%,
      color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%) 38%,
      rgba(255, 255, 255, 0) 74%
    ),
    radial-gradient(
      circle at 58% 44%,
      rgba(255, 255, 255, 0.7) 0%,
      rgba(255, 255, 255, 0.16) 34%,
      rgba(255, 255, 255, 0) 68%
    );
  filter: blur(1px);
}

.card-illustration {
  position: relative;
  z-index: 1;
  width: min(100%, 132px);
  height: auto;
  filter: drop-shadow(0 12px 20px rgba(15, 23, 42, 0.08));
}

.exam-card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
  padding-top: 0.9rem;
  border-top: 1px solid rgba(226, 232, 240, 0.82);
}

.meta-chip {
  padding: 0.24rem 0.62rem;
  color: #475569;
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid rgba(148, 163, 184, 0.16);
}

.meta-chip svg {
  width: 0.95rem;
  height: 0.95rem;
  stroke: var(--card-accent);
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 1.8;
}

.welcome-empty {
  display: grid;
  justify-items: center;
  gap: 0.95rem;
  width: min(100%, 34rem);
  margin: 3.75rem auto 0;
  padding: 0;
  color: #0f172a;
  text-align: center;
}

.welcome-empty strong,
.welcome-empty p {
  margin: 0;
}

.welcome-empty-art {
  display: grid;
  place-items: center;
  width: 6.75rem;
  height: 6.75rem;
  border-radius: 999px;
  background: radial-gradient(circle, rgba(226, 232, 240, 0.44) 0%, rgba(255, 255, 255, 0) 74%);
}

.welcome-empty-art svg {
  width: 5rem;
  height: 5rem;
}

.welcome-empty strong {
  font-size: 1.18rem;
  font-weight: 800;
}

.welcome-empty p {
  color: #64748b;
  line-height: 1.72;
  max-width: 24rem;
}

.list-enter-active,
.list-leave-active {
  transition:
    opacity var(--motion-duration-slow) var(--motion-ease-emphasized),
    transform var(--motion-duration-slow) var(--motion-ease-emphasized);
}

.list-leave-active {
  position: absolute;
  pointer-events: none;
}

.list-move {
  transition: transform var(--motion-duration-slow) var(--motion-ease-emphasized);
}

.list-enter-from {
  opacity: 0;
  transform: translateY(calc(var(--motion-distance-page) * 0.66));
}

.list-leave-to {
  opacity: 0;
  transform: translateY(calc(var(--motion-distance-page) * -0.66));
}

.welcome-empty-fade-enter-active,
.welcome-empty-fade-leave-active {
  transition:
    opacity var(--motion-duration-slow) var(--motion-ease-emphasized),
    transform var(--motion-duration-slow) var(--motion-ease-emphasized);
}

.welcome-empty-fade-enter-from,
.welcome-empty-fade-leave-to {
  opacity: 0;
  transform: translateY(calc(var(--motion-distance-page) * 0.66));
}

@keyframes fade-lift {
  from {
    opacity: 0;
    transform: translateY(12px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (hover: hover) and (pointer: fine) {
  .exam-card:hover {
    transform: translateY(-4px);
    border-color: color-mix(in srgb, var(--card-accent) 40%, #ffffff 60%);
    box-shadow:
      0 28px 62px rgba(15, 23, 42, 0.11),
      0 0 0 1px var(--card-glow);
  }

  .search-clear:hover {
    color: #64748b;
    background: rgba(241, 245, 249, 0.92);
  }
}

@media (prefers-reduced-motion: reduce) {
  .list-enter-active,
  .list-leave-active,
  .list-move,
  .welcome-empty-fade-enter-active,
  .welcome-empty-fade-leave-active,
  .exam-card,
  .auth-button,
  .auth-profile,
  .category-tab {
    transition-duration: 0.01ms !important;
    animation-duration: 0.01ms !important;
  }

  .list-enter-from,
  .list-leave-to,
  .welcome-empty-fade-enter-from,
  .welcome-empty-fade-leave-to {
    opacity: 1;
    transform: none;
  }
}

@media (max-width: 640px) {
  .welcome-empty {
    margin-top: 2.5rem;
  }

  .welcome-empty-art {
    width: 5.75rem;
    height: 5.75rem;
  }

  .welcome-empty-art svg {
    width: 4.3rem;
    height: 4.3rem;
  }
}

@media (max-width: 1080px) {
  .welcome-main {
    padding-top: 2.25rem;
  }

  .welcome-controls {
    align-items: stretch;
    justify-content: center;
  }

  .welcome-search {
    width: 100%;
    max-width: 24rem;
  }
}

@media (max-width: 900px) {
  .welcome-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .welcome-auth {
    width: 100%;
    justify-content: flex-end;
    flex-wrap: wrap;
  }

  .exam-card {
    min-height: 0;
  }
}

@media (max-width: 640px) {
  .welcome-view {
    padding: 1rem 0.9rem 1.5rem;
  }

  .welcome-brand {
    width: 100%;
  }

  .welcome-auth {
    justify-content: flex-start;
  }

  .auth-button {
    min-width: calc(50% - 0.3rem);
    justify-content: center;
  }

  .auth-profile {
    max-width: 100%;
  }

  .auth-profile span {
    max-width: 9rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .welcome-copy h1 {
    font-size: 2.4rem;
  }

  .welcome-grid-cards {
    grid-template-columns: 1fr;
  }

  .exam-card {
    width: 100%;
    max-width: none;
  }

  .exam-card-main {
    grid-template-columns: minmax(0, 1fr);
  }

  .exam-card-art {
    order: -1;
    min-height: 108px;
  }
}
</style>
