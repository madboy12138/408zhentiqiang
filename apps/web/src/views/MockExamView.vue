<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import MockExamResumeConflictDialog from '../components/MockExamResumeConflictDialog.vue'
import ExamWorkspaceIllustration from '../components/workspace/ExamWorkspaceIllustration.vue'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'
import { useMockExamPage } from '../composables/pages/useMockExamPage'

const route = useRoute()
const recordsPanelRef = ref(null)
const { currentExamWorkspaceCard, currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)
const currentExamTitle = computed(() => currentExamWorkspaceCard.value?.title || '真题模考')
const currentExamSubtitle = computed(() => currentExamWorkspaceCard.value?.subtitle || '按年份开始模考')

const {
  statsLoading,
  historyErrorText,
  statsErrorText,
  actionErrorText,
  creating,
  isLoggedIn,
  openLoginDialog,
  formatScore,
  formatMinutesCompact,
  historyHydratedOnce,
  analyticsReady,
  yearCards,
  selectedYear,
  selectedYearCard,
  selectedYearHistoryRows,
  globalOverviewPanel,
  heroMeta,
  heroTagList,
  heroBannerText,
  heroBannerActionLabel,
  heroBannerActionMode,
  heroBannerStateLabel,
  heroBannerVisible,
  resumeConflictDialogOpen,
  resumeConflictSession,
  dashboardTrendFeedback,
  dashboardStats,
  launchChecklist,
  updateSelectedYear,
  handleHeroBannerAction,
  closeResumeConflictDialog,
  confirmResumeConflict,
  openHistoryResult,
  openHistoryReview
} = useMockExamPage()

function showHistoryPanel() {
  recordsPanelRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

const heroFooterStats = computed(() => {
  const metrics = []

  if (dashboardStats.value?.[1]) {
    metrics.push({
      key: 'best',
      icon: 'trend',
      ...dashboardStats.value[1]
    })
  }

  metrics.push({
    key: 'feedback',
    icon: 'feedback',
    label: dashboardTrendFeedback.value.label,
    value: dashboardTrendFeedback.value.value,
    detail: dashboardTrendFeedback.value.detail
  })

  if (dashboardStats.value?.[2]) {
    metrics.push({
      key: 'pace',
      icon: 'clock',
      ...dashboardStats.value[2]
    })
  }

  if (dashboardStats.value?.[3]) {
    metrics.push({
      key: 'accuracy',
      icon: 'target',
      ...dashboardStats.value[3]
    })
  }

  return metrics
})
</script>

<template>
  <section class="mock-exam-view learn-grid-page" :style="currentExamAccentStyle">
    <section v-if="!isLoggedIn" class="login-hero">
      <div class="login-hero-copy">
        <span class="eyebrow">真题模考</span>
        <h2>登录后继续</h2>
        <p>继续上次进度。</p>
      </div>

      <div class="login-hero-side">
        <div class="login-hero-visual" aria-hidden="true">
          <div class="login-hero-art-shell">
            <ExamWorkspaceIllustration
              :icon-key="currentExamWorkspaceCard?.iconKey || 'cpu-core'"
              :id-prefix="`mock-login-${route.query?.exam || 'default'}`"
              class="login-hero-art"
            />
          </div>
        </div>
        <div class="login-feature-list">
          <span v-for="item in launchChecklist" :key="item">{{ item }}</span>
        </div>
        <button type="button" class="btn primary" @click="openLoginDialog">登录后继续</button>
      </div>
    </section>

    <template v-else>
      <section class="campaign-shell">
        <div class="campaign-main">
          <header class="workspace-title">
            <h1>模考</h1>
            <p class="workspace-subtitle">{{ currentExamTitle }} · {{ currentExamSubtitle }}</p>
          </header>

          <section class="year-sidebar" aria-label="年份切换">
            <div class="year-nav-shell">
              <div v-if="yearCards.length" class="year-nav-scroll learn-soft-scroll">
                <div class="year-nav">
                  <button
                    v-for="item in yearCards"
                    :key="item.year"
                    type="button"
                    class="year-nav-item"
                    :class="[`nav-tone-${item.navTone}`, { active: item.year === selectedYear }]"
                    @click="updateSelectedYear(item.year)"
                  >
                    <div class="year-nav-main">
                      <div class="year-nav-heading">
                        <strong>{{ item.year }}</strong>
                        <span class="year-nav-state" :class="[`tone-${item.navTone}`, `variant-${item.navVariant}`]">
                          <span
                            v-if="item.navTone === 'active' || item.navTone === 'processing'"
                            class="year-nav-state-dot"
                            aria-hidden="true"
                          ></span>
                          {{ item.navLabel }}
                        </span>
                      </div>
                      <div class="year-nav-details">
                        <span class="year-nav-meta">{{ item.metaText }}</span>
                        <span v-if="item.showSelectedScore" class="year-nav-score">
                          <span class="year-nav-score-label">{{ item.selectedScoreLabel }}</span>
                          <strong>{{ item.selectedScoreText }}</strong>
                        </span>
                      </div>
                    </div>
                  </button>
                </div>
              </div>

              <div v-else class="state sidebar-empty">年份加载中...</div>
            </div>
          </section>

          <section class="global-overview-panel" aria-label="概览">
            <div class="section-copy overview-copy-head">
              <h3>概览</h3>
            </div>

            <div class="global-overview-grid">
              <article class="overview-block tone-blue">
                <div class="overview-heading">
                  <span class="overview-icon" aria-hidden="true">
                    <svg viewBox="0 0 20 20">
                      <path d="M4.5 14.75h11" />
                      <path d="M5 10.5 8 7.5l2.5 2.5L15 5.5" />
                    </svg>
                  </span>
                  <span>{{ globalOverviewPanel.progress.label }}</span>
                </div>
                <strong>{{ globalOverviewPanel.progress.value }}</strong>
                <p>{{ globalOverviewPanel.progress.hint }}</p>
                <div class="overview-progress-track" aria-hidden="true">
                  <span :style="{ width: `${globalOverviewPanel.progress.percent}%` }"></span>
                </div>
              </article>

              <article class="overview-block tone-orange">
                <div class="overview-heading">
                  <span class="overview-icon" aria-hidden="true">
                    <svg viewBox="0 0 20 20">
                      <path d="M10 2.5 3.5 6v8L10 17.5 16.5 14V6L10 2.5Z" />
                      <circle cx="10" cy="10" r="2.2" />
                    </svg>
                  </span>
                  <span>{{ globalOverviewPanel.diagnosis.label }}</span>
                </div>
                <strong>{{ globalOverviewPanel.diagnosis.value }}</strong>
                <p>{{ globalOverviewPanel.diagnosis.detail }}</p>
              </article>

              <article class="overview-block tone-emerald">
                <div class="overview-heading">
                  <span class="overview-icon" aria-hidden="true">
                    <svg viewBox="0 0 20 20">
                      <path d="M5.25 5.25h9.5v9.5h-9.5z" />
                      <path d="M7.5 10h5" />
                      <path d="M10 7.5v5" />
                    </svg>
                  </span>
                  <span>{{ globalOverviewPanel.accumulation.label }}</span>
                </div>
                <strong>{{ globalOverviewPanel.accumulation.value }}</strong>
                <p>{{ globalOverviewPanel.accumulation.objectiveText }}</p>
                <p>{{ globalOverviewPanel.accumulation.subjectiveText }}</p>
              </article>
            </div>
          </section>

          <section class="dashboard-panel">
            <section class="hero-panel">
              <div class="hero-main">
                <div class="hero-content">
                  <div class="hero-card-head">
                    <div class="hero-copy">
                      <p class="hero-kicker">{{ currentExamTitle }}</p>
                      <h2>{{ heroMeta.title }}</h2>
                      <p>{{ heroMeta.summary }}</p>
                    </div>
                  </div>

                  <div class="hero-primary-stat">
                    <span>{{ dashboardStats[0]?.label || '本年均分' }}</span>
                    <strong>{{ dashboardStats[0]?.value || '--' }}</strong>
                    <p>{{ dashboardStats[0]?.detail || '暂无' }}</p>
                  </div>

                  <div v-if="heroTagList.length" class="hero-tags">
                    <span v-for="item in heroTagList" :key="item.label" class="status-tag" :class="item.tone">
                      {{ item.label }}
                    </span>
                  </div>

                  <div
                    v-if="heroBannerVisible"
                    class="hero-banner"
                    :class="{ 'is-updating': heroBannerActionMode === 'view_result', 'is-review-ready': heroBannerActionMode === 'review' }"
                  >
                    <div class="hero-banner-copy">
                      <span class="hero-banner-state">{{ heroBannerStateLabel || '建议' }}</span>
                      <p>{{ heroBannerText }}</p>
                    </div>

                    <div class="hero-side-actions">
                      <button type="button" class="btn secondary" @click="showHistoryPanel">
                        {{ heroMeta.secondaryActionLabel }}
                      </button>
                      <button
                        type="button"
                        class="btn primary hero-primary-cta"
                        :class="{ 'is-review-cta': heroBannerActionMode === 'review' }"
                        :disabled="creating || !selectedYearCard"
                        @click="handleHeroBannerAction"
                      >
                        <span>{{ creating ? '创建中...' : heroBannerActionLabel }}</span>
                        <svg viewBox="0 0 20 20" aria-hidden="true">
                          <path d="M4.75 10h10.5" />
                          <path d="m10.75 5 4.5 5-4.5 5" />
                        </svg>
                      </button>
                    </div>
                  </div>
                </div>

                <div class="hero-visual" aria-hidden="true">
                  <span class="hero-visual-halo"></span>
                  <ExamWorkspaceIllustration
                    :icon-key="currentExamWorkspaceCard?.iconKey || 'cpu-core'"
                    :id-prefix="`mock-hero-${route.query?.exam || 'default'}`"
                    class="hero-visual-art"
                  />
                </div>
              </div>

              <div v-if="heroFooterStats.length" class="hero-footer-stats">
                <article
                  v-for="item in heroFooterStats"
                  :key="item.key"
                  class="hero-footer-stat stat-card"
                  :class="[`metric-${item.key}`]"
                >
                  <div class="hero-footer-icon" :class="`icon-${item.icon}`" aria-hidden="true">
                    <svg v-if="item.icon === 'trend'" viewBox="0 0 20 20">
                      <path d="M4 13.5 8 9.5l2.8 2.8L16 7" />
                      <path d="M12.5 7H16v3.5" />
                    </svg>
                    <svg v-else-if="item.icon === 'feedback'" viewBox="0 0 20 20">
                      <path d="M4.5 5.5h11" />
                      <path d="M4.5 10h8" />
                      <path d="M4.5 14.5h6" />
                    </svg>
                    <svg v-else-if="item.icon === 'clock'" viewBox="0 0 20 20">
                      <circle cx="10" cy="10" r="6.5" />
                      <path d="M10 6.5v3.9l2.5 1.8" />
                    </svg>
                    <svg v-else viewBox="0 0 20 20">
                      <circle cx="10" cy="10" r="6.5" />
                      <path d="m10 6.5 1.2 2.4 2.6.4-1.9 1.9.5 2.7-2.4-1.3-2.4 1.3.5-2.7-1.9-1.9 2.6-.4z" />
                    </svg>
                  </div>
                  <div class="hero-footer-copy">
                    <span>{{ item.label }}</span>
                    <strong>{{ item.value }}</strong>
                    <p>{{ item.detail }}</p>
                  </div>
                </article>
              </div>

              <p v-if="actionErrorText" class="error-text">{{ actionErrorText }}</p>
            </section>
            <div v-if="statsLoading && !analyticsReady" class="state dashboard-state">数据加载中...</div>
            <div v-else-if="statsErrorText && !analyticsReady" class="state error dashboard-state">
              <strong>数据暂不可用</strong>
              <p>{{ statsErrorText }}</p>
            </div>
          </section>

          <section ref="recordsPanelRef" class="records-panel task-panel">
            <div class="section-copy">
              <h3>记录</h3>
            </div>

            <div class="tab-panel">
              <div class="task-list">
                <article v-if="historyErrorText && historyHydratedOnce" class="task-item task-alert">
                  <div class="task-main">
                    <strong>{{ historyErrorText }}</strong>
                  </div>
                </article>

                <template v-else-if="selectedYearHistoryRows.length">
                  <article v-for="item in selectedYearHistoryRows" :key="item.id" class="task-item timeline-item">
                    <div class="task-head">
                      <div class="task-main">
                        <div class="task-heading">
                          <strong>{{ item.year }} 年模考</strong>
                          <div v-if="item.tags?.length" class="record-tags">
                            <span v-for="tag in item.tags" :key="tag.label" class="status-tag" :class="tag.tone">{{ tag.label }}</span>
                          </div>
                        </div>
                        <p>{{ item.displayDescription }}</p>
                        <p v-if="item.durationText">{{ item.durationText }}</p>
                      </div>

                      <div class="task-actions">
                        <template v-if="item.showActions">
                          <button type="button" class="btn secondary small" @click="openHistoryResult(item)">
                            {{ item.resultActionLabel }}
                          </button>
                          <button type="button" class="btn ghost small" @click="openHistoryReview(item)">
                            {{ item.reviewActionLabel }}
                          </button>
                        </template>
                      </div>
                    </div>

                    <div class="task-metrics timeline-metrics">
                      <template v-if="item.isAbandoned">
                        <div class="record-metric metric-progress">
                          <span>已答</span>
                          <strong>{{ item.answeredCount }}/{{ item.totalCount }}</strong>
                        </div>
                        <div class="record-metric metric-duration">
                          <span>用时</span>
                          <strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong>
                        </div>
                      </template>
                      <template v-else>
                        <div v-if="item.finalScoreReady" class="record-metric metric-total">
                          <span>总分</span>
                          <strong>{{ formatScore(item.finalTotalScore, item.finalTotalPossible) }}</strong>
                        </div>
                        <div class="record-metric metric-objective">
                          <span>客观题</span>
                          <strong>{{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</strong>
                        </div>
                        <div class="record-metric metric-subjective">
                          <span>主观题</span>
                          <strong>{{ formatScore(item.subjectiveAwardedScore, item.subjectiveTotalScore) }}</strong>
                        </div>
                        <div class="record-metric metric-duration">
                          <span>耗时</span>
                          <strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong>
                        </div>
                      </template>
                    </div>
                  </article>
                </template>

                <article v-else-if="historyHydratedOnce" class="task-item empty-task">
                  <div class="task-main">
                    <strong>{{ selectedYear }} 年暂无记录</strong>
                  </div>
                </article>
              </div>
            </div>
          </section>
        </div>
      </section>
    </template>

    <MockExamResumeConflictDialog
      :is-open="resumeConflictDialogOpen"
      :session="resumeConflictSession"
      @close="closeResumeConflictDialog"
      @confirm="confirmResumeConflict"
    />
  </section>
</template>

<style scoped>
.mock-exam-view {
  width: min(1280px, 100%);
  margin: 0 auto;
  display: grid;
  gap: 32px;
  padding: 56px clamp(20px, 4vw, 40px) 36px;
  color: var(--text-main);
  background: var(--bg-primary);
  background-image: radial-gradient(circle at top right, rgba(96, 165, 250, 0.08), transparent 45%),
                    radial-gradient(circle at bottom left, rgba(59, 130, 246, 0.05), transparent 40%);
  min-height: 100vh;
}

.campaign-shell,
.campaign-main,
.global-overview-panel,
.year-sidebar,
.dashboard-panel,
.task-panel,
.tab-panel,
.task-list,
.section-copy,
.workspace-title,
.login-hero-copy {
  display: grid;
}

.campaign-shell,
.campaign-main {
  gap: 24px;
}

.workspace-title {
  justify-items: center;
  gap: 14px;
  text-align: center;
  padding: 20px 0 10px;
  animation: fadeInDown 0.6s ease-out;
}

@keyframes fadeInDown {
  0% { opacity: 0; transform: translateY(-20px); }
  100% { opacity: 1; transform: translateY(0); }
}

.workspace-title h1,
.section-copy h3,
.login-hero-copy h2 {
  margin: 0;
  color: var(--text-main);
}

.workspace-title h1 {
  font-size: clamp(2.8rem, 6vw, 4.4rem);
  line-height: 1;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.workspace-subtitle {
  max-width: 40rem;
  margin: 0;
  color: var(--text-muted);
  font-size: 1.1rem;
  line-height: 1.7;
}

.section-copy {
  gap: 8px;
}

.section-copy h3 {
  font-size: 1.25rem;
  font-weight: 800;
  line-height: 1.3;
}

.overview-copy-head h3 {
  font-size: 1.1rem;
  color: var(--text-muted);
}

.section-copy p,
.login-hero-copy p,
.hero-copy p,
.task-main p,
.state p,
.overview-block p,
.stat-card p,
.hero-footer-copy p {
  margin: 0;
  color: var(--text-muted);
  line-height: 1.6;
}

.year-sidebar {
  gap: 12px;
  min-width: 0;
}

.year-nav-shell,
.hero-panel,
.overview-block,
.task-item,
.login-hero {
  border: 1px solid var(--glass-border);
  background: var(--glass-panel);
  box-shadow: var(--shadow-glass);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border-radius: 16px;
  transition: var(--transition-base);
}

.year-nav-shell {
  padding: 12px;
  overflow: hidden;
}

.year-nav-scroll {
  overflow-x: auto;
  overflow-y: hidden;
  padding-bottom: 8px;
}

.year-nav {
  display: inline-flex;
  gap: 12px;
  min-width: 100%;
}

.year-nav-item {
  min-width: 176px;
  display: grid;
  gap: 12px;
  align-content: start;
  padding: 16px 20px;
  text-align: left;
  border: 1px solid transparent;
  border-radius: 12px;
  background: transparent;
  cursor: pointer;
  transition: var(--transition-base);
}

.year-nav-item:hover {
  transform: translateY(-2px);
  background: rgba(248, 250, 252, 0.6);
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
}

.year-nav-item.active {
  border-color: rgba(59, 130, 246, 0.3);
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9), rgba(239, 246, 255, 0.7));
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.15);
}

.year-nav-main {
  display: grid;
  gap: 10px;
  min-width: 0;
}

.year-nav-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.year-nav-heading strong {
  color: var(--text-main);
  font-size: 1.15rem;
  line-height: 1;
  font-weight: 800;
}

.year-nav-details {
  display: grid;
  gap: 6px;
}

.year-nav-meta {
  color: #94a3b8;
  font-size: 0.8rem;
  font-weight: 600;
  line-height: 1.45;
}

.year-nav-score {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
  white-space: nowrap;
}

.year-nav-score-label {
  color: #94a3b8;
  font-size: 0.75rem;
  font-weight: 600;
}

.year-nav-score strong {
  color: var(--card-accent-strong);
  font-size: 0.96rem;
  line-height: 1;
  font-weight: 800;
}

.year-nav-state {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.04);
  color: var(--text-muted);
  font-size: 0.75rem;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
}

.year-nav-state.variant-text {
  padding: 0;
  background: transparent;
}

.year-nav-state.tone-active,
.year-nav-state.tone-processing {
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent-strong);
}

.year-nav-state.tone-review {
  background: rgba(251, 146, 60, 0.1);
  color: #c2410c;
}

.year-nav-state.tone-idle {
  color: var(--text-muted);
}

.year-nav-state.tone-neutral {
  color: #374151;
}

.year-nav-state-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  background: currentColor;
  flex: none;
  animation: pulseDot 2s infinite;
}

@keyframes pulseDot {
  0% { transform: scale(0.9); opacity: 0.7; }
  50% { transform: scale(1.2); opacity: 1; }
  100% { transform: scale(0.9); opacity: 0.7; }
}

.global-overview-panel {
  gap: 16px;
}

.global-overview-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
}

.overview-block {
  min-height: 180px;
  display: grid;
  gap: 14px;
  padding: 24px;
  border-radius: 20px;
  transition: var(--transition-base);
}

.overview-block:hover {
  transform: translateY(-4px);
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.08);
}

.overview-heading {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  color: var(--text-muted);
  font-size: 0.85rem;
  font-weight: 700;
}

.overview-icon {
  width: 40px;
  height: 40px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  background: rgba(248, 250, 252, 0.94);
  box-shadow: 0 4px 10px rgba(0,0,0,0.02);
}

.overview-icon svg,
.hero-footer-icon svg {
  width: 20px;
  height: 20px;
  stroke: currentColor;
  stroke-width: 2;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.overview-block.tone-blue .overview-icon,
.overview-block.tone-blue strong {
  color: #3b82f6;
}

.overview-block.tone-orange .overview-icon,
.overview-block.tone-orange strong {
  color: #f97316;
}

.overview-block.tone-emerald .overview-icon,
.overview-block.tone-emerald strong {
  color: #10b981;
}

.overview-block strong {
  color: var(--text-main);
  font-size: 2.4rem;
  line-height: 1;
  font-weight: 800;
}

.overview-progress-track {
  margin-top: auto;
  height: 10px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(226, 232, 240, 0.82);
  box-shadow: inset 0 1px 2px rgba(0,0,0,0.05);
}

.overview-progress-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
  transition: width 1s cubic-bezier(0.4, 0, 0.2, 1);
}

.dashboard-panel {
  gap: 16px;
}

.dashboard-state {
  min-height: 160px;
}

.hero-panel,
.login-hero {
  border-radius: 20px;
}

.hero-panel {
  position: relative;
  overflow: hidden;
  padding: 32px;
  display: grid;
  gap: 28px;
  background:
    radial-gradient(circle at 80% 20%, rgba(59, 130, 246, 0.08), transparent 30%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.95) 0%, rgba(248, 250, 252, 0.85) 100%);
}

.hero-main {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(260px, 340px);
  gap: 24px;
  align-items: center;
}

.hero-content {
  display: grid;
  gap: 20px;
  min-width: 0;
}

.hero-card-head,
.hero-copy {
  display: grid;
  gap: 12px;
}

.hero-kicker {
  margin: 0;
  color: var(--card-accent-strong);
  font-size: 0.9rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.hero-copy h2 {
  margin: 0;
  color: var(--text-main);
  font-size: clamp(2.2rem, 4vw, 3.6rem);
  line-height: 1.1;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.hero-primary-stat {
  display: grid;
  gap: 8px;
}

.hero-primary-stat span,
.task-metrics span,
.hero-footer-copy span {
  color: var(--text-muted);
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.hero-primary-stat strong {
  color: var(--text-main);
  font-size: clamp(3.2rem, 7vw, 4.8rem);
  line-height: 1;
  font-weight: 900;
  letter-spacing: -0.02em;
}

.hero-tags,
.record-tags,
.login-feature-list,
.task-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.hero-banner {
  display: grid;
  gap: 20px;
  padding: 24px;
  border-radius: 16px;
  border: 1px solid rgba(15, 23, 42, 0.05);
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.04);
}

.hero-banner-copy {
  display: grid;
  gap: 10px;
}

.hero-banner-state {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  min-height: 26px;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(241, 245, 249, 0.8);
  color: var(--card-accent-strong);
  font-size: 0.75rem;
  font-weight: 800;
}

.hero-side-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.hero-visual {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 260px;
  animation: float 6s ease-in-out infinite;
}

.hero-visual-halo {
  position: absolute;
  inset: 10%;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.15) 0%, transparent 70%);
  filter: blur(20px);
}

.hero-visual-art {
  position: relative;
  z-index: 1;
  width: min(100%, 240px);
  height: auto;
  filter: drop-shadow(0 24px 36px rgba(15, 23, 42, 0.1));
}

.hero-footer-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  padding-top: 10px;
  border-top: 1px solid rgba(226, 232, 240, 0.6);
}

.stat-card.hero-footer-stat {
  min-height: 0;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 14px;
  align-items: start;
  padding: 20px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.75);
  border: 1px solid rgba(226, 232, 240, 0.8);
  transition: var(--transition-base);
}

.stat-card.hero-footer-stat:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.05);
}

.hero-footer-icon {
  width: 42px;
  height: 42px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  background: rgba(248, 250, 252, 0.9);
  color: var(--card-accent);
  box-shadow: inset 0 2px 4px rgba(255,255,255,0.5);
}

.hero-footer-copy {
  display: grid;
  gap: 6px;
}

.hero-footer-copy strong {
  color: var(--text-main);
  font-size: 1.4rem;
  line-height: 1.1;
  font-weight: 800;
}

.task-panel {
  gap: 20px;
}

.task-list {
  gap: 16px;
}

.task-item {
  gap: 20px;
  padding: 24px 28px;
  border-radius: 16px;
}

.task-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 24px;
}

.task-main {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.task-main strong {
  color: var(--text-main);
  font-size: 1.15rem;
  font-weight: 800;
}

.task-heading {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.task-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  padding-top: 20px;
  border-top: 1px solid rgba(226, 232, 240, 0.6);
}

.record-metric {
  min-width: 0;
  display: grid;
  gap: 8px;
}

.task-metrics strong {
  color: var(--text-main);
  font-size: 1.1rem;
  line-height: 1.2;
  font-weight: 800;
}

.metric-total strong {
  color: var(--card-accent);
  font-size: 1.25rem;
}

.task-alert {
  background: rgba(254, 242, 242, 0.8);
  border-color: rgba(248, 113, 113, 0.2);
}

.login-hero {
  padding: 40px;
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(280px, auto);
  gap: 32px;
  align-items: center;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9) 0%, rgba(248, 250, 252, 0.8) 100%);
}

.login-hero-copy {
  gap: 12px;
}

.login-hero-copy h2 {
  font-size: 2.6rem;
  line-height: 1.1;
  font-weight: 900;
}

.login-hero-side {
  display: grid;
  gap: 20px;
  justify-items: start;
}

.login-hero-visual {
  width: 100%;
  display: flex;
  justify-content: flex-end;
}

.login-hero-art-shell {
  width: 160px;
  height: 150px;
  display: grid;
  place-items: center;
  border-radius: 16px;
  background: rgba(248, 250, 252, 0.8);
  box-shadow: inset 0 2px 4px rgba(255,255,255,0.8);
}

.login-hero-art {
  width: 100%;
  max-width: 130px;
  filter: drop-shadow(0 16px 24px rgba(15, 23, 42, 0.1));
}

.login-feature-list span {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
  padding: 0 14px;
  border-radius: 999px;
  background: #ffffff;
  color: var(--text-muted);
  font-size: 0.8rem;
  font-weight: 700;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}

.eyebrow,
.status-tag {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 800;
}

.eyebrow {
  width: fit-content;
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent-strong);
}

.status-tag.blue,
.status-tag.processing,
.status-tag.active {
  background: rgba(59, 130, 246, 0.1);
  color: #1d4ed8;
}

.status-tag.review {
  background: rgba(251, 146, 60, 0.1);
  color: #c2410c;
}

.status-tag.violet {
  background: rgba(139, 124, 255, 0.1);
  color: #6d5cf6;
}

.status-tag.orange {
  background: rgba(251, 146, 60, 0.1);
  color: #c2410c;
}

.status-tag.abandoned {
  background: rgba(148, 163, 184, 0.14);
  color: #475569;
}

.status-tag.emerald {
  background: rgba(52, 211, 153, 0.1);
  color: #047857;
}

.state {
  min-height: 140px;
  display: grid;
  place-items: center;
  text-align: center;
  padding: 24px;
  border: 2px dashed rgba(148, 163, 184, 0.2);
  border-radius: 16px;
  background: rgba(248, 250, 252, 0.6);
}

.state strong {
  color: var(--text-main);
}

.state.error,
.error-text {
  color: #dc2626;
}

.error-text {
  margin: 0;
  font-size: 0.9rem;
  font-weight: 700;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  border-radius: 10px;
  border: 1px solid transparent;
  padding: 0 20px;
  font-size: 0.92rem;
  font-weight: 800;
  cursor: pointer;
  transition: var(--transition-base);
}

.btn:hover:not(:disabled) {
  transform: translateY(-2px);
}

.btn.primary {
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-accent-strong) 100%);
  color: #ffffff;
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.25);
}

.btn.primary:hover:not(:disabled) {
  box-shadow: 0 12px 28px rgba(59, 130, 246, 0.35);
}

.btn.secondary {
  background: #ffffff;
  color: var(--text-main);
  border-color: rgba(226, 232, 240, 0.9);
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
}

.btn.ghost {
  background: rgba(239, 246, 255, 0.8);
  color: var(--card-accent-strong);
  border-color: rgba(191, 219, 254, 0.5);
}

.btn.small {
  min-height: 38px;
  padding: 0 16px;
  font-size: 0.85rem;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.hero-primary-cta {
  gap: 10px;
}

.hero-primary-cta svg {
  width: 16px;
  height: 16px;
  stroke: currentColor;
  stroke-width: 2.5;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

@media (max-width: 1100px) {
  .global-overview-grid,
  .hero-footer-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 920px) {
  .mock-exam-view {
    gap: 28px;
    padding-top: 40px;
  }

  .hero-main,
  .login-hero,
  .task-head {
    grid-template-columns: 1fr;
    display: grid;
  }

  .task-head {
    gap: 16px;
  }

  .hero-visual {
    min-height: 200px;
    order: -1;
  }

  .hero-side-actions,
  .task-actions {
    width: 100%;
  }

  .task-actions {
    justify-content: flex-start;
  }
}

@media (max-width: 720px) {
  .mock-exam-view {
    padding-inline: 20px;
  }

  .workspace-title h1 {
    font-size: 2.8rem;
  }

  .global-overview-grid,
  .hero-footer-stats,
  .task-metrics {
    grid-template-columns: 1fr;
  }

  .hero-panel,
  .task-item,
  .login-hero {
    padding: 24px;
  }

  .year-nav-item {
    min-width: 160px;
  }

  .task-actions > *,
  .hero-side-actions > *,
  .login-hero-side > .btn {
    width: 100%;
  }
}

@media (max-width: 560px) {
  .workspace-title h1,
  .hero-copy h2,
  .login-hero-copy h2 {
    font-size: 2.2rem;
  }

  .year-nav-item {
    min-width: 152px;
    padding: 14px 16px;
  }

  .year-nav-heading,
  .year-nav-details {
    gap: 8px;
  }

  .year-nav-score {
    white-space: normal;
  }
}
</style>

