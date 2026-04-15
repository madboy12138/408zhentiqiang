<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import ExamWorkspaceIllustration from '../components/workspace/ExamWorkspaceIllustration.vue'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'
import { useMockExamPage } from '../composables/pages/useMockExamPage'

const route = useRoute()
const recordsPanelRef = ref(null)
const { currentExamWorkspaceCard, currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)
const currentExamTitle = computed(() => currentExamWorkspaceCard.value?.title || '真题模考')
const currentExamSubtitle = computed(() => currentExamWorkspaceCard.value?.subtitle || '历年题卷训练工作台')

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
  dashboardTrendFeedback,
  dashboardStats,
  launchChecklist,
  updateSelectedYear,
  handleHeroBannerAction,
  openHistoryResult,
  openHistoryReview
} = useMockExamPage()

function showHistoryPanel() {
  recordsPanelRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
</script>

<template>
  <section class="mock-exam-view learn-grid-page" :style="currentExamAccentStyle">
    <section v-if="!isLoggedIn" class="login-hero">
      <div class="login-hero-copy">
        <span class="eyebrow">真题模考</span>
        <h2>登录后接着刷整卷记录</h2>
        <p>年份进度、复盘档案和最近结果都会留在这里，回来就能直接续上。</p>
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
        <button type="button" class="btn primary" @click="openLoginDialog">登录后开始</button>
      </div>
    </section>

    <template v-else>
      <section class="campaign-shell">
        <aside class="year-sidebar">
          <div class="sidebar-header">
            <span class="eyebrow muted">全局训练轴</span>
          </div>

          <div class="year-nav-shell">
            <div v-if="yearCards.length" class="year-nav-scroll learn-soft-scroll">
              <div class="year-nav">
                <button
                  v-for="item in yearCards"
                  :key="item.year"
                  type="button"
                  class="year-nav-item"
                  :class="[item.status ? `status-${item.status.tone}` : 'idle', { active: item.year === selectedYear }]"
                  @click="updateSelectedYear(item.year)"
                >
                  <span class="year-nav-rail" aria-hidden="true"></span>

                  <div class="year-nav-copy">
                    <div class="year-nav-heading">
                      <strong>{{ item.year }}</strong>
                      <span v-if="item.year === selectedYear" class="year-nav-hint">{{ item.metricHint }}</span>
                    </div>
                    <div v-if="item.year !== selectedYear" class="year-nav-meta">
                      {{ item.status?.label || item.highlightTag?.label || item.metricHint }}
                    </div>
                    <div v-if="item.year === selectedYear" class="year-nav-tags">
                      <span v-if="item.status" class="status-tag" :class="item.status.tone">{{ item.status.label }}</span>
                      <span v-else-if="item.highlightTag" class="status-tag" :class="item.highlightTag.tone">{{ item.highlightTag.label }}</span>
                    </div>
                  </div>

                  <div
                    class="year-nav-orb"
                    :style="{
                      '--year-ring-progress': `${item.scoreRingPercent}%`,
                      '--year-ring-color': item.ringColor
                    }"
                    aria-hidden="true"
                  >
                    <span>{{ item.scoreRingLabel }}</span>
                  </div>
                </button>
              </div>
            </div>

            <div v-else class="state sidebar-empty">正在整理可开练年份，稍后会在这里显示。</div>
          </div>
        </aside>

        <div class="campaign-main">
          <header class="workspace-title">
            <span class="eyebrow muted">真题模考</span>
            <h1>历年题卷</h1>
            <p class="workspace-subtitle">{{ currentExamTitle }} · {{ currentExamSubtitle }}</p>
          </header>

          <section class="global-overview-panel" aria-label="全局刷卷总览">
            <div class="section-copy overview-copy-head">
              <span class="overview-panel-title">{{ globalOverviewPanel.title }}</span>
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
            <div class="section-copy dashboard-copy">
              <span class="eyebrow muted">本年数据概览</span>
            </div>

            <section class="hero-panel">
              <div class="hero-card-head">
                <div class="hero-copy">
                  <span class="eyebrow">{{ currentExamTitle }}</span>
                  <h2>{{ heroMeta.title }}</h2>
                  <p>{{ heroMeta.summary }}</p>
                </div>
              </div>

              <span class="hero-visual" aria-hidden="true">
                <span class="hero-visual-halo"></span>
                <ExamWorkspaceIllustration
                  :icon-key="currentExamWorkspaceCard?.iconKey || 'cpu-core'"
                  :id-prefix="`mock-hero-${route.query?.exam || 'default'}`"
                  class="hero-visual-art"
                />
              </span>

              <div class="hero-primary-stat">
                <span>{{ dashboardStats[0]?.label || '本年均分' }}</span>
                <strong>{{ dashboardStats[0]?.value || '--' }}</strong>
                <p>{{ dashboardStats[0]?.detail || '完成首场模考后显示' }}</p>
              </div>

              <div v-if="heroTagList.length" class="hero-tags">
                <span v-for="item in heroTagList" :key="item.label" class="status-tag" :class="item.tone">{{ item.label }}</span>
              </div>

              <div
                v-if="heroBannerVisible"
                class="hero-banner"
                :class="{ 'is-updating': heroBannerActionMode === 'view_result', 'is-review-ready': heroBannerActionMode === 'review' }"
              >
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

                <div class="hero-banner-copy">
                  <span class="hero-banner-state">{{ heroBannerStateLabel || '智能建议' }}</span>
                  <p>{{ heroBannerText }}</p>
                </div>
              </div>

              <p v-if="actionErrorText" class="error-text">{{ actionErrorText }}</p>
            </section>

            <div v-if="statsLoading && !analyticsReady" class="state dashboard-state">正在汇总模考数据...</div>
            <div v-else-if="statsErrorText && !analyticsReady" class="state error dashboard-state">
              <strong>数据看板暂时不可用</strong>
              <p>{{ statsErrorText }}</p>
            </div>
            <div v-else class="dashboard-stage">
              <article
                v-if="dashboardStats[1]"
                class="stat-card metric-best"
                :class="[dashboardStats[1].tone, `chip-${String(dashboardStats[1].chip || '').toLowerCase()}`]"
              >
                <div class="stat-card-top">
                  <span>{{ dashboardStats[1].label }}</span>
                  <em>{{ dashboardStats[1].chip }}</em>
                </div>
                <strong>{{ dashboardStats[1].value }}</strong>
                <p>{{ dashboardStats[1].detail }}</p>
                <span class="stat-card-visual" aria-hidden="true">
                  <svg viewBox="0 0 72 72">
                    <path d="M14 47 28 33l10 10 20-20" />
                    <path d="M47 23h11v11" />
                    <circle cx="28" cy="33" r="4" />
                    <circle cx="58" cy="23" r="4" />
                  </svg>
                </span>
              </article>

              <article class="stat-card metric-feedback" :class="dashboardTrendFeedback.tone">
                <div class="stat-card-top">
                  <span>{{ dashboardTrendFeedback.label }}</span>
                  <em>{{ dashboardTrendFeedback.chip }}</em>
                </div>
                <strong>{{ dashboardTrendFeedback.value }}</strong>
                <p>{{ dashboardTrendFeedback.detail }}</p>

                <div class="feedback-metrics">
                  <div v-if="dashboardStats[2]" class="feedback-metric metric-pace-inline">
                    <span>{{ dashboardStats[2].label }}</span>
                    <strong>{{ dashboardStats[2].value }}</strong>
                    <p>{{ dashboardStats[2].detail }}</p>
                  </div>
                  <div v-if="dashboardStats[3]" class="feedback-metric metric-accuracy-inline">
                    <span>{{ dashboardStats[3].label }}</span>
                    <strong>{{ dashboardStats[3].value }}</strong>
                    <p>{{ dashboardStats[3].detail }}</p>
                  </div>
                </div>

                <span class="stat-card-visual" aria-hidden="true">
                  <svg viewBox="0 0 72 72">
                    <path d="M18 20h36" />
                    <path d="M18 32h28" />
                    <path d="M18 44h32" />
                    <path d="m46 48 7 7 11-14" />
                  </svg>
                </span>
              </article>
            </div>
          </section>

          <section ref="recordsPanelRef" class="records-panel task-panel">
            <div class="section-copy">
              <span class="eyebrow muted">训练档案</span>
              <h3>历次模考记录</h3>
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
                    <div class="task-main">
                      <div class="task-heading">
                        <strong>{{ item.year }} 年真题模考</strong>
                        <div v-if="item.tags?.length" class="record-tags">
                          <span v-for="tag in item.tags" :key="tag.label" class="status-tag" :class="tag.tone">{{ tag.label }}</span>
                        </div>
                      </div>
                      <p>{{ item.displayDescription }}</p>
                      <p v-if="item.durationText">{{ item.durationText }}</p>
                    </div>

                    <div class="task-metrics timeline-metrics">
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
                    </div>

                    <div class="task-actions">
                      <button type="button" class="btn secondary small" @click="openHistoryResult(item)">{{ item.resultActionLabel }}</button>
                      <button type="button" class="btn ghost small" @click="openHistoryReview(item)">{{ item.reviewActionLabel }}</button>
                    </div>
                  </article>
                </template>

                <article v-else-if="historyHydratedOnce" class="task-item empty-task">
                  <div class="task-main">
                    <strong>{{ selectedYear }} 年还没有形成复盘档案</strong>
                    <p>完成这年的整卷训练并进入复盘后，这里的卡片会按轮次收录下来。</p>
                  </div>
                </article>
              </div>
            </div>
          </section>
        </div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.mock-exam-view {
  width: min(1108px, 100%);
  margin: 0 auto;
  display: grid;
  gap: 24px;
  padding: 44px 0 28px;
  color: var(--learn-text-body);
}

.campaign-shell {
  display: grid;
  grid-template-columns: 224px minmax(0, 1fr);
  gap: 36px;
  align-items: start;
}

.campaign-main {
  display: grid;
  gap: 20px;
}

.hero-panel,
.login-hero {
  border: 1px solid var(--learn-line-faint);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.97);
  box-shadow: var(--learn-panel-shadow-xs);
}

.hero-panel {
  padding: 20px;
}

.login-hero {
  padding: 22px;
}

.global-overview-panel,
.year-sidebar,
.dashboard-panel,
.task-panel {
  display: grid;
  gap: 12px;
  padding: 0;
}

.section-copy,
.sidebar-header,
.workspace-title,
.login-hero-copy {
  display: grid;
  gap: 6px;
}

.workspace-title h1,
.section-copy h3,
.login-hero-copy h2 {
  margin: 0;
  color: var(--learn-text-strong);
}

.workspace-title h1 {
  font-size: 2.25rem;
  line-height: 1.04;
  letter-spacing: -0.06em;
}

.workspace-subtitle {
  margin: 0;
  color: var(--learn-text-muted);
  font-size: 0.92rem;
  line-height: 1.55;
}

.section-copy h3 {
  font-size: 1rem;
  line-height: 1.2;
}

.section-copy p,
.login-hero-copy p,
.hero-copy p,
.task-main p,
.state p,
.overview-block p,
.stat-card p {
  margin: 0;
  color: var(--learn-text-muted);
  line-height: 1.5;
}

.section-copy p,
.overview-panel-title {
  font-size: 0.72rem;
  font-weight: 800;
  color: var(--learn-text-soft);
}

.global-overview-panel {
  gap: 10px;
}

.global-overview-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.overview-block {
  min-height: 134px;
  display: grid;
  gap: 8px;
  padding: 16px 18px;
  border: 1px solid var(--learn-line-faint);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: var(--learn-panel-shadow-xs);
}

.overview-heading {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--learn-text-muted);
  font-size: 0.72rem;
  font-weight: 800;
}

.overview-icon {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: rgba(248, 250, 252, 0.96);
  border: 1px solid rgba(241, 245, 249, 1);
}

.overview-icon svg {
  width: 14px;
  height: 14px;
  stroke: currentColor;
  stroke-width: 1.7;
  fill: none;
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
  font-size: 1.55rem;
  line-height: 1;
  letter-spacing: -0.04em;
}

.overview-progress-track {
  margin-top: auto;
  height: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(226, 232, 240, 0.7);
}

.overview-progress-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
}

.year-sidebar {
  display: grid;
  gap: 14px;
  align-self: start;
  position: sticky;
  top: 104px;
  min-width: 0;
}

.year-nav-shell {
  position: relative;
  min-height: 0;
  padding: 14px 12px 14px 14px;
  border: 1px solid rgba(226, 232, 240, 0.88);
  border-radius: 28px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.78) 0%, rgba(245, 248, 255, 0.68) 100%);
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.02),
    0 18px 36px rgba(15, 23, 42, 0.05);
  backdrop-filter: blur(12px);
}

.year-nav-scroll {
  max-height: none;
  overflow-y: visible;
  padding-right: 2px;
}

.year-nav {
  display: grid;
  gap: 10px;
}

.year-nav-item {
  position: relative;
  width: 100%;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  min-height: 66px;
  gap: 12px;
  padding: 12px 12px 12px 16px;
  text-align: left;
  border: 1px solid rgba(226, 232, 240, 0.7);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.7);
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.02),
    0 10px 24px rgba(15, 23, 42, 0.04);
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease, background 0.2s ease;
}

.btn:hover:not(:disabled) {
  transform: translateY(-2px);
}

.year-nav-item:hover {
  transform: none;
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.02),
    0 14px 28px rgba(15, 23, 42, 0.05);
  background: rgba(255, 255, 255, 0.86);
}

.year-nav-rail {
  position: absolute;
  top: 10px;
  bottom: 10px;
  left: 5px;
  width: 3px;
  border-radius: 999px;
  background: linear-gradient(180deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
  opacity: 0;
  transition: opacity 0.2s ease;
}

.year-nav-item.active {
  min-height: 86px;
  padding: 14px 14px 14px 20px;
  border-color: rgba(226, 232, 240, 0.9);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(247, 249, 255, 0.96) 100%);
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.02),
    0 16px 30px color-mix(in srgb, var(--card-accent) 16%, rgba(15, 23, 42, 0.02));
}

.year-nav-item.active .year-nav-rail {
  opacity: 1;
}

.year-nav-item.status-review:not(.active) {
  border-color: transparent;
}

.year-nav-item.status-processing:not(.active),
.year-nav-item.status-active:not(.active) {
  border-color: transparent;
}

.year-nav-copy {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.year-nav-heading {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 8px;
}

.year-nav-heading strong {
  color: var(--learn-text-body);
  font-size: 1rem;
  line-height: 1;
}

.year-nav-item.active .year-nav-heading strong {
  color: var(--learn-text-strong);
  font-size: 1.08rem;
}

.year-nav-hint {
  display: inline-flex;
  align-items: center;
  min-height: 18px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(248, 250, 252, 0.96);
  color: var(--learn-text-soft);
  font-size: 0.62rem;
  font-weight: 700;
  white-space: nowrap;
}

.year-nav-meta {
  color: var(--learn-text-soft);
  font-size: 0.64rem;
  font-weight: 700;
  line-height: 1.2;
}

.year-nav-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.year-nav-item.active .year-nav-hint {
  background: rgba(248, 250, 252, 0.96);
  color: var(--learn-text-muted);
  padding: 0 8px;
  min-height: 20px;
}

.year-nav-orb {
  position: relative;
  width: 42px;
  height: 42px;
  flex: none;
  border-radius: 999px;
  display: grid;
  place-items: center;
  background:
    conic-gradient(var(--year-ring-color, #94a3b8) 0 var(--year-ring-progress, 0%), rgba(226, 232, 240, 0.96) var(--year-ring-progress, 0%) 100%);
  box-shadow:
    inset 0 1px 1px rgba(255, 255, 255, 0.9),
    0 6px 14px rgba(15, 23, 42, 0.08);
}

.year-nav-orb::before {
  content: '';
  position: absolute;
  inset: 4px;
  border-radius: inherit;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(226, 232, 240, 0.86);
}

.year-nav-orb span {
  position: relative;
  z-index: 1;
  color: var(--learn-text-muted);
  font-size: 0.64rem;
  font-weight: 800;
  line-height: 1;
}

.year-nav-item.active .year-nav-orb {
  width: 50px;
  height: 50px;
  box-shadow:
    inset 0 1px 1px rgba(255, 255, 255, 0.96),
    0 10px 22px color-mix(in srgb, var(--card-accent) 22%, rgba(15, 23, 42, 0.02));
}

.dashboard-panel {
  display: grid;
  grid-template-columns: minmax(0, 1.32fr) minmax(280px, 0.78fr);
  gap: 16px;
  align-items: stretch;
}

.dashboard-copy,
.dashboard-state {
  grid-column: 1 / -1;
}

.hero-panel {
  display: grid;
  gap: 18px;
  min-height: 0;
  grid-column: 1;
  position: relative;
  overflow: hidden;
  background:
    radial-gradient(circle at 88% 18%, color-mix(in srgb, var(--card-accent) 14%, #ffffff 86%), transparent 24%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(247, 249, 255, 0.97) 100%);
}

.hero-panel::after {
  content: '';
  position: absolute;
  right: -28px;
  bottom: -30px;
  width: 180px;
  height: 180px;
  border-radius: 999px;
  background: radial-gradient(circle, color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%) 0%, rgba(79, 124, 255, 0.02) 52%, transparent 72%);
  pointer-events: none;
}

.hero-card-head {
  display: block;
  padding-right: 196px;
}

.hero-copy {
  display: grid;
  gap: 8px;
}

.hero-copy h2 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 2.48rem;
  line-height: 1.06;
  letter-spacing: -0.05em;
}

.hero-visual {
  position: absolute;
  top: 14px;
  right: 138px;
  width: 128px;
  height: 128px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 32px;
  background: radial-gradient(circle at 50% 50%, rgba(255, 255, 255, 0.82) 0%, rgba(255, 255, 255, 0) 78%);
  z-index: 1;
}

.hero-visual-halo {
  position: absolute;
  inset: 18px;
  border-radius: 999px;
  background:
    radial-gradient(circle, color-mix(in srgb, var(--card-accent) 22%, #ffffff 78%) 0%, rgba(255, 255, 255, 0.08) 54%, rgba(255, 255, 255, 0) 76%),
    radial-gradient(circle at 54% 42%, rgba(255, 255, 255, 0.9) 0%, rgba(255, 255, 255, 0.08) 30%, rgba(255, 255, 255, 0) 68%);
  filter: blur(1px);
}

.hero-visual-art {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 112px;
  filter: drop-shadow(0 14px 22px rgba(15, 23, 42, 0.08));
}

.hero-primary-stat {
  display: grid;
  gap: 6px;
  padding-top: 10px;
}

.hero-primary-stat span,
.stat-card-top span,
.task-metrics span {
  color: var(--learn-text-muted);
  font-size: 0.72rem;
  font-weight: 800;
}

.hero-primary-stat strong {
  color: var(--learn-text-strong);
  font-size: 3.3rem;
  line-height: 1;
  letter-spacing: -0.05em;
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
  position: relative;
  padding-top: 4px;
}

.hero-banner.is-review-ready {
  background: transparent;
}

.hero-banner.is-updating {
  background: transparent;
}

.hero-banner-copy {
  display: grid;
  gap: 4px;
  min-width: 0;
  padding: 14px 16px;
  padding-right: 170px;
  border: 1px solid rgba(226, 232, 240, 0.9);
  border-radius: 16px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 255, 0.95) 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7);
}

.hero-banner-state {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  min-height: 22px;
  padding: 0 9px;
  border-radius: 999px;
  background: rgba(248, 250, 252, 0.96);
  color: var(--learn-text-muted);
  font-size: 0.68rem;
  font-weight: 800;
}

.hero-banner p {
  margin: 0;
  color: var(--learn-text-body);
  line-height: 1.45;
}

.hero-side-actions {
  position: absolute;
  top: -126px;
  right: 0;
  width: 174px;
  display: grid;
  gap: 10px;
  z-index: 2;
}

.hero-primary-cta {
  min-height: 54px;
  padding: 0 18px 0 22px;
  gap: 8px;
  font-size: 0.92rem;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.26),
    0 10px 24px color-mix(in srgb, var(--card-accent) 28%, rgba(15, 23, 42, 0.03));
}

.hero-primary-cta svg {
  width: 15px;
  height: 15px;
  stroke: currentColor;
  stroke-width: 2;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.hero-primary-cta.is-review-cta {
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-illustration-end) 58%, var(--card-illustration-alt) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.26),
    0 14px 30px color-mix(in srgb, var(--card-accent) 32%, rgba(15, 23, 42, 0.03));
}

.dashboard-stage {
  grid-column: 2;
  display: grid;
  grid-template-rows: minmax(188px, auto) minmax(176px, auto);
  gap: 16px;
}

.stat-card {
  min-height: 156px;
  display: grid;
  align-content: start;
  gap: 10px;
  padding: 18px 20px;
  border: 1px solid var(--learn-line-faint);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: var(--learn-panel-shadow-xs);
  position: relative;
  overflow: hidden;
}

.stat-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.stat-card-top em {
  display: inline-flex;
  align-items: center;
  min-height: 22px;
  padding: 0 9px;
  border-radius: 999px;
  font-style: normal;
  font-size: 0.68rem;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.stat-card strong {
  color: var(--learn-text-strong);
  font-size: 2rem;
  line-height: 1;
  letter-spacing: -0.05em;
}

.stat-card.metric-best {
  min-height: 188px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 252, 255, 0.96) 100%);
}

.stat-card.metric-feedback {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(249, 250, 255, 0.95) 100%);
}

.stat-card-visual {
  position: absolute;
  right: 16px;
  bottom: 14px;
  width: 72px;
  height: 72px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  opacity: 0.92;
  pointer-events: none;
}

.stat-card-visual svg {
  width: 100%;
  height: 100%;
  fill: none;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.metric-best .stat-card-visual svg {
  stroke: rgba(79, 124, 255, 0.62);
}

.metric-feedback .stat-card-visual svg {
  stroke: rgba(139, 124, 255, 0.66);
}

.stat-card.chip-average em {
  background: rgba(79, 124, 255, 0.08);
  color: #4664d9;
}

.stat-card.chip-top em {
  background: rgba(79, 124, 255, 0.08);
  color: #4664d9;
}

.stat-card.chip-trend em {
  background: rgba(139, 124, 255, 0.1);
  color: #6d28d9;
}

.feedback-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-top: 2px;
}

.feedback-metric {
  display: grid;
  gap: 4px;
  padding: 12px 12px 10px;
  border: 1px solid rgba(241, 245, 249, 0.96);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.84);
}

.feedback-metric span {
  color: var(--learn-text-muted);
  font-size: 0.7rem;
  font-weight: 800;
}

.feedback-metric strong {
  color: var(--learn-text-strong);
  font-size: 1.45rem;
  line-height: 1;
  letter-spacing: -0.04em;
}

.feedback-metric p {
  margin: 0;
  color: var(--learn-text-muted);
  line-height: 1.4;
}

.tab-panel,
.task-list {
  display: grid;
  gap: 10px;
}

.task-item {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) auto auto;
  gap: 14px;
  align-items: center;
  padding: 15px 16px;
  border: 1px solid var(--learn-line-faint);
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.97);
  box-shadow: var(--learn-panel-shadow-xs);
}

.task-alert {
  background: rgba(255, 247, 247, 0.96);
  border-color: rgba(248, 113, 113, 0.18);
}

.task-main {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.task-main strong {
  color: var(--learn-text-strong);
  font-size: 0.96rem;
  letter-spacing: -0.03em;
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
  gap: 10px;
}

.record-metric {
  min-width: 60px;
  display: grid;
  gap: 4px;
}

.task-metrics strong {
  color: var(--learn-text-strong);
  font-size: 0.9rem;
  letter-spacing: -0.03em;
}

.metric-total strong {
  color: var(--card-accent);
  font-size: 1.08rem;
}

.task-actions {
  justify-content: flex-end;
}

.login-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(260px, auto);
  gap: 24px;
  align-items: center;
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent) 12%, #ffffff 88%), transparent 26%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 255, 0.95) 100%);
}

.login-hero-copy h2 {
  font-size: 2rem;
  line-height: 1.06;
  letter-spacing: -0.05em;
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
  border-radius: 28px;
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
  min-height: 26px;
  padding: 0 11px;
  border-radius: 999px;
  background: rgba(248, 250, 252, 0.96);
  color: var(--learn-text-body);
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
  font-weight: 800;
}

.eyebrow {
  width: fit-content;
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
}

.eyebrow.muted {
  background: rgba(248, 250, 252, 0.96);
  color: var(--learn-text-body);
}

.status-tag.blue,
.status-tag.processing,
.status-tag.active {
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
}

.status-tag.violet,
.status-tag.review {
  background: rgba(139, 124, 255, 0.12);
  color: #6d5cf6;
}

.status-tag.orange {
  background: rgba(251, 146, 60, 0.14);
  color: #c2410c;
}

.status-tag.emerald {
  background: rgba(52, 211, 153, 0.14);
  color: #047857;
}

.state {
  min-height: 120px;
  display: grid;
  place-items: center;
  text-align: center;
  padding: 20px;
  border: 1px dashed rgba(148, 163, 184, 0.28);
  border-radius: 18px;
  background: rgba(248, 250, 252, 0.9);
}

.state strong {
  color: var(--learn-text-strong);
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
  min-height: 44px;
  border-radius: 999px;
  border: 1px solid transparent;
  padding: 0 18px;
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease, background 0.2s ease, color 0.2s ease;
}

.btn.primary {
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
  color: #ffffff;
  box-shadow: 0 8px 24px color-mix(in srgb, var(--card-accent) 22%, rgba(15, 23, 42, 0.03));
}

.btn.secondary {
  background: #ffffff;
  color: var(--learn-text-strong);
  border-color: color-mix(in srgb, var(--card-accent) 10%, #e2e8f0 90%);
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
}

.btn.ghost {
  background: rgba(239, 246, 255, 0.92);
  color: var(--card-accent-strong);
  border-color: color-mix(in srgb, var(--card-accent) 22%, #dbeafe 78%);
}

.btn.small {
  min-height: 34px;
  padding: 0 12px;
  font-size: 0.74rem;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  box-shadow: none;
}

@media (max-width: 1240px) {
  .mock-exam-view {
    width: min(980px, 100%);
  }

  .campaign-shell {
    grid-template-columns: 1fr;
  }

  .year-sidebar {
    position: static;
  }

  .year-nav-shell {
    padding-left: 0;
  }

  .year-nav-shell::before {
    display: none;
  }

  .year-nav-scroll {
    max-height: none;
    overflow-y: visible;
  }

  .year-nav {
    grid-template-columns: repeat(auto-fit, minmax(92px, 1fr));
  }
}

@media (max-width: 940px) {
  .global-overview-grid,
  .dashboard-panel {
    grid-template-columns: 1fr;
  }

  .dashboard-stage,
  .hero-panel {
    grid-column: 1;
  }

  .dashboard-stage {
    grid-template-columns: 1fr;
    grid-template-rows: auto;
  }

  .hero-banner,
  .login-hero {
    flex-direction: column;
    align-items: flex-start;
  }

  .hero-card-head {
    padding-right: 0;
  }

  .hero-visual {
    position: static;
    order: -1;
  }

  .task-item,
  .login-hero {
    grid-template-columns: 1fr;
  }

  .hero-side-actions,
  .task-actions {
    justify-content: flex-start;
  }

  .hero-side-actions {
    position: static;
    width: 100%;
    grid-template-columns: 1fr;
  }

  .hero-banner {
    display: grid;
    gap: 12px;
    padding-top: 0;
  }

  .hero-banner-copy {
    padding-right: 16px;
  }

  .feedback-metrics {
    grid-template-columns: 1fr;
  }

  .task-item {
    align-items: stretch;
  }

  .task-metrics {
    width: 100%;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .mock-exam-view {
    gap: 16px;
    padding: 28px 0 20px;
  }

  .hero-panel,
  .login-hero {
    padding: 18px;
    border-radius: 18px;
  }

  .global-overview-grid,
  .year-nav,
  .task-list {
    gap: 12px;
  }

  .workspace-title h1 {
    font-size: 1.9rem;
  }

  .task-metrics {
    grid-template-columns: 1fr;
  }

  .task-actions,
  .login-feature-list {
    width: 100%;
  }

  .task-actions > *,
  .hero-side-actions > *,
  .login-hero-side > .btn {
    width: 100%;
  }
}

@media (max-width: 560px) {
  .hero-copy h2,
  .login-hero-copy h2 {
    font-size: 1.64rem;
  }

  .year-nav-item,
  .task-item {
    padding: 14px;
  }

  .hero-banner {
    padding: 12px;
  }

  .hero-banner-copy {
    padding: 12px 14px;
  }
}
</style>
