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
        <h2>登录后继续模考</h2>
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
            <h1>历年模考</h1>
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

              <div v-else class="state sidebar-empty">正在加载年份...</div>
            </div>
          </section>

          <section class="global-overview-panel" aria-label="年度概览">
            <div class="section-copy overview-copy-head">
              <h3>年度概览</h3>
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
                    <p>{{ dashboardStats[0]?.detail || '待生成' }}</p>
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
                      <span class="hero-banner-state">{{ heroBannerStateLabel || '智能建议' }}</span>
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
                        <span>{{ creating ? '正在创建考试...' : heroBannerActionLabel }}</span>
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
            <div v-if="statsLoading && !analyticsReady" class="state dashboard-state">正在汇总模考数据...</div>
            <div v-else-if="statsErrorText && !analyticsReady" class="state error dashboard-state">
              <strong>数据看板暂时不可用</strong>
              <p>{{ statsErrorText }}</p>
            </div>
          </section>

          <section ref="recordsPanelRef" class="records-panel task-panel">
            <div class="section-copy">
              <h3>模考记录</h3>
            </div>

            <div class="tab-panel">
              <div class="task-list">
                <article v-if="historyErrorText && historyHydratedOnce" class="task-item task-alert">
                  <div class="task-main">
                    <strong>年份记录暂时不可用</strong>
                    <p>{{ historyErrorText }}</p>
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
                          <span>即时判分题</span>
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
                    <strong>{{ selectedYear }} 年还没有记录</strong>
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
  color: var(--learn-text-body);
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
  gap: 12px;
  text-align: center;
  padding: 16px 0 4px;
}

.workspace-title h1,
.section-copy h3,
.login-hero-copy h2 {
  margin: 0;
  color: #111827;
}

.workspace-title h1 {
  font-size: clamp(2.8rem, 6vw, 4.4rem);
  line-height: 0.96;
  font-weight: 700;
}

.workspace-subtitle {
  max-width: 40rem;
  margin: 0;
  color: #6b7280;
  font-size: 1rem;
  line-height: 1.7;
}

.section-copy {
  gap: 8px;
}

.section-copy h3 {
  font-size: 1.18rem;
  font-weight: 700;
  line-height: 1.25;
}

.overview-copy-head h3 {
  font-size: 1rem;
  color: #374151;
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
  color: #6b7280;
  line-height: 1.6;
}

.year-sidebar {
  gap: 10px;
  min-width: 0;
}

.year-nav-shell,
.hero-panel,
.overview-block,
.task-item,
.login-hero {
  border: 1px solid rgba(15, 23, 42, 0.04);
  background: rgba(255, 255, 255, 0.98);
  box-shadow:
    0 4px 20px rgba(15, 23, 42, 0.04),
    0 1px 3px rgba(15, 23, 42, 0.02);
}

.year-nav-shell {
  padding: 8px;
  border-radius: 8px;
  overflow: hidden;
}

.year-nav-scroll {
  overflow-x: auto;
  overflow-y: hidden;
  padding-bottom: 4px;
}

.year-nav {
  display: inline-flex;
  gap: 10px;
  min-width: 100%;
}

.year-nav-item {
  min-width: 168px;
  display: grid;
  gap: 10px;
  align-content: start;
  padding: 14px 16px;
  text-align: left;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease, background 0.18s ease;
}

.year-nav-item:hover {
  transform: translateY(-1px);
  background: rgba(248, 250, 252, 0.88);
}

.year-nav-item.active {
  border-color: color-mix(in srgb, var(--card-accent) 24%, rgba(15, 23, 42, 0.04));
  background: color-mix(in srgb, var(--card-accent) 8%, #ffffff 92%);
  box-shadow:
    0 10px 24px rgba(15, 23, 42, 0.06),
    inset 0 1px 0 rgba(255, 255, 255, 0.82);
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
  color: #111827;
  font-size: 1.05rem;
  line-height: 1;
  font-weight: 700;
}

.year-nav-details {
  display: grid;
  gap: 6px;
}

.year-nav-meta {
  color: #9ca3af;
  font-size: 0.74rem;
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
  color: #9ca3af;
  font-size: 0.7rem;
  font-weight: 600;
}

.year-nav-score strong {
  color: #111827;
  font-size: 0.88rem;
  line-height: 1;
  font-weight: 700;
}

.year-nav-state {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.04);
  color: #6b7280;
  font-size: 0.72rem;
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
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
}

.year-nav-state.tone-review {
  background: rgba(251, 146, 60, 0.1);
  color: #c2410c;
}

.year-nav-state.tone-idle {
  color: #6b7280;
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
}

.global-overview-panel {
  gap: 14px;
}

.global-overview-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.overview-block {
  min-height: 176px;
  display: grid;
  gap: 12px;
  padding: 22px;
  border-radius: 8px;
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.overview-block:hover {
  transform: translateY(-2px);
  box-shadow:
    0 14px 30px rgba(15, 23, 42, 0.07),
    0 2px 6px rgba(15, 23, 42, 0.03);
}

.overview-heading {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: #6b7280;
  font-size: 0.78rem;
  font-weight: 700;
}

.overview-icon {
  width: 34px;
  height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  background: rgba(248, 250, 252, 0.94);
}

.overview-icon svg,
.hero-footer-icon svg {
  width: 18px;
  height: 18px;
  stroke: currentColor;
  stroke-width: 1.7;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.overview-block.tone-blue .overview-icon,
.overview-block.tone-blue strong {
  color: var(--learn-brand-blue);
}

.overview-block.tone-orange .overview-icon,
.overview-block.tone-orange strong {
  color: var(--learn-brand-orange);
}

.overview-block.tone-emerald .overview-icon,
.overview-block.tone-emerald strong {
  color: var(--learn-brand-emerald);
}

.overview-block strong {
  color: #111827;
  font-size: 2.15rem;
  line-height: 1;
  font-weight: 700;
}

.overview-progress-track {
  margin-top: auto;
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(226, 232, 240, 0.82);
}

.overview-progress-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
}

.dashboard-panel {
  gap: 14px;
}

.dashboard-state {
  min-height: 152px;
}

.hero-panel,
.login-hero {
  border-radius: 8px;
}

.hero-panel {
  position: relative;
  overflow: hidden;
  padding: 28px;
  display: grid;
  gap: 24px;
  background:
    radial-gradient(circle at 78% 18%, color-mix(in srgb, var(--card-accent) 8%, #ffffff 92%), transparent 22%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.99) 0%, rgba(248, 250, 252, 0.96) 100%);
}

.hero-main {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(240px, 320px);
  gap: 24px;
  align-items: center;
}

.hero-content {
  display: grid;
  gap: 18px;
  min-width: 0;
}

.hero-card-head,
.hero-copy {
  display: grid;
  gap: 10px;
}

.hero-kicker {
  margin: 0;
  color: var(--card-accent-strong);
  font-size: 0.82rem;
  font-weight: 700;
}

.hero-copy h2 {
  margin: 0;
  color: #111827;
  font-size: clamp(2rem, 4vw, 3.3rem);
  line-height: 1;
  font-weight: 700;
}

.hero-primary-stat {
  display: grid;
  gap: 6px;
}

.hero-primary-stat span,
.task-metrics span,
.hero-footer-copy span {
  color: #6b7280;
  font-size: 0.76rem;
  font-weight: 700;
}

.hero-primary-stat strong {
  color: #111827;
  font-size: clamp(3rem, 7vw, 4.4rem);
  line-height: 0.95;
  font-weight: 700;
}

.hero-tags,
.record-tags,
.login-feature-list,
.task-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.hero-banner {
  display: grid;
  gap: 16px;
  padding: 18px;
  border-radius: 8px;
  border: 1px solid rgba(15, 23, 42, 0.05);
  background: rgba(248, 250, 252, 0.84);
}

.hero-banner-copy {
  display: grid;
  gap: 8px;
}

.hero-banner-state {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  min-height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.96);
  color: #6b7280;
  font-size: 0.7rem;
  font-weight: 700;
}

.hero-side-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.hero-visual {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 240px;
}

.hero-visual-halo {
  position: absolute;
  inset: 14%;
  border-radius: 999px;
  background:
    radial-gradient(circle, color-mix(in srgb, var(--card-accent) 16%, #ffffff 84%) 0%, rgba(255, 255, 255, 0.08) 52%, rgba(255, 255, 255, 0) 78%),
    radial-gradient(circle at 54% 42%, rgba(255, 255, 255, 0.9) 0%, rgba(255, 255, 255, 0.08) 30%, rgba(255, 255, 255, 0) 68%);
}

.hero-visual-art {
  position: relative;
  z-index: 1;
  width: min(100%, 220px);
  height: auto;
  filter: drop-shadow(0 20px 32px rgba(15, 23, 42, 0.08));
}

.hero-footer-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  padding-top: 4px;
  border-top: 1px solid rgba(226, 232, 240, 0.82);
}

.stat-card.hero-footer-stat {
  min-height: 0;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 12px;
  align-items: start;
  padding: 16px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid rgba(226, 232, 240, 0.76);
  box-shadow: none;
}

.hero-footer-icon {
  width: 36px;
  height: 36px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  background: rgba(248, 250, 252, 0.94);
  color: var(--card-accent);
}

.hero-footer-copy {
  display: grid;
  gap: 4px;
}

.hero-footer-copy strong {
  color: #111827;
  font-size: 1.3rem;
  line-height: 1.1;
  font-weight: 700;
}

.task-panel {
  gap: 16px;
}

.task-list {
  gap: 14px;
}

.task-item {
  gap: 18px;
  padding: 20px 22px;
  border-radius: 8px;
}

.task-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 18px;
}

.task-main {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.task-main strong {
  color: #111827;
  font-size: 1rem;
  font-weight: 700;
}

.task-heading {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.task-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  padding-top: 16px;
  border-top: 1px solid rgba(226, 232, 240, 0.82);
}

.record-metric {
  min-width: 0;
  display: grid;
  gap: 6px;
}

.task-metrics strong {
  color: #111827;
  font-size: 1rem;
  line-height: 1.2;
  font-weight: 700;
}

.metric-total strong {
  color: var(--card-accent);
}

.task-alert {
  background: rgba(255, 247, 247, 0.96);
  border-color: rgba(248, 113, 113, 0.18);
}

.login-hero {
  padding: 24px;
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(260px, auto);
  gap: 24px;
  align-items: center;
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent) 12%, #ffffff 88%), transparent 26%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 255, 0.95) 100%);
}

.login-hero-copy {
  gap: 6px;
}

.login-hero-copy h2 {
  font-size: 2rem;
  line-height: 1.08;
  font-weight: 700;
}

.login-hero-side {
  display: grid;
  gap: 16px;
  justify-items: start;
}

.login-hero-visual {
  width: 100%;
  display: flex;
  justify-content: flex-end;
}

.login-hero-art-shell {
  width: 148px;
  height: 132px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  background:
    radial-gradient(circle, color-mix(in srgb, var(--card-accent) 16%, #ffffff 84%) 0%, rgba(255, 255, 255, 0.08) 54%, rgba(255, 255, 255, 0) 78%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.84) 0%, rgba(248, 250, 252, 0.74) 100%);
}

.login-hero-art {
  width: 100%;
  max-width: 126px;
  filter: drop-shadow(0 14px 22px rgba(15, 23, 42, 0.08));
}

.login-feature-list span {
  display: inline-flex;
  align-items: center;
  min-height: 28px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(248, 250, 252, 0.96);
  color: #475569;
  font-size: 0.74rem;
  font-weight: 700;
}

.eyebrow,
.status-tag {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 700;
}

.eyebrow {
  width: fit-content;
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
}

.status-tag.blue,
.status-tag.processing,
.status-tag.active {
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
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
  min-height: 120px;
  display: grid;
  place-items: center;
  text-align: center;
  padding: 20px;
  border: 1px dashed rgba(148, 163, 184, 0.28);
  border-radius: 8px;
  background: rgba(248, 250, 252, 0.9);
}

.state strong {
  color: #111827;
}

.state.error,
.error-text {
  color: #b91c1c;
}

.error-text {
  margin: 0;
  font-size: 0.86rem;
  font-weight: 700;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 40px;
  border-radius: 8px;
  border: 1px solid transparent;
  padding: 0 16px;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease, background 0.18s ease, color 0.18s ease;
}

.btn:hover:not(:disabled) {
  transform: translateY(-1px);
}

.btn.primary {
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
  color: #ffffff;
  box-shadow: 0 8px 22px color-mix(in srgb, var(--card-accent) 20%, rgba(15, 23, 42, 0.03));
}

.btn.secondary {
  background: #ffffff;
  color: #111827;
  border-color: rgba(226, 232, 240, 0.96);
}

.btn.ghost {
  background: rgba(239, 246, 255, 0.9);
  color: var(--card-accent-strong);
  border-color: color-mix(in srgb, var(--card-accent) 18%, #dbeafe 82%);
}

.btn.small {
  min-height: 36px;
  padding: 0 14px;
  font-size: 0.76rem;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  box-shadow: none;
}

.hero-primary-cta {
  gap: 8px;
}

.hero-primary-cta svg {
  width: 14px;
  height: 14px;
  stroke: currentColor;
  stroke-width: 2;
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
    gap: 24px;
    padding-top: 36px;
  }

  .hero-main,
  .login-hero,
  .task-head {
    grid-template-columns: 1fr;
    display: grid;
  }

  .task-head {
    gap: 14px;
  }

  .hero-visual {
    min-height: 180px;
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
    padding-inline: 16px;
  }

  .workspace-title h1 {
    font-size: 2.5rem;
  }

  .global-overview-grid,
  .hero-footer-stats,
  .task-metrics {
    grid-template-columns: 1fr;
  }

  .hero-panel,
  .task-item,
  .login-hero {
    padding: 18px;
  }

  .year-nav-item {
    min-width: 156px;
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
    font-size: 2rem;
  }

  .year-nav-item {
    min-width: 148px;
    padding: 12px 14px;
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
