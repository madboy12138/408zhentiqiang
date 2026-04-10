<script setup>
import { useMockExamPage } from '../composables/pages/useMockExamPage'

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
  formatMinutesLong,
  historyHydratedOnce,
  analyticsReady,
  yearCards,
  recommendation,
  selectedYear,
  selectedYearCard,
  selectedYearHistoryRows,
  globalOverviewPanel,
  selectedYearSummary,
  selectedYearFocusFacts,
  heroBannerText,
  heroBannerActionLabel,
  heroBannerActionMode,
  heroBannerStateLabel,
  heroBannerVisible,
  dashboardStats,
  launchChecklist,
  updateSelectedYear,
  handleHeroBannerAction,
  openHistoryResult,
  openHistoryReview
} = useMockExamPage()
</script>

<template>
  <section class="mock-exam-view">
    <header class="module-head">
      <span class="module-eyebrow">真题模考</span>
      <h2>真题模考</h2>
      <p>按年份进入年度真题模考，持续追踪作答状态、成绩变化与考后复盘进度。</p>
    </header>

    <section v-if="!isLoggedIn" class="login-hero">
      <div class="login-hero-copy">
        <span class="eyebrow">真题模考</span>
        <h2>登录后开启年度真题模考</h2>
        <p>保存模考进度、历史记录与复盘数据。</p>
      </div>
      <div class="login-hero-actions">
        <div class="login-feature-list">
          <span v-for="item in launchChecklist" :key="item">{{ item }}</span>
        </div>
        <button type="button" class="btn primary" @click="openLoginDialog">登录后开始</button>
      </div>
    </section>

    <template v-else>
        <section class="global-overview-panel" aria-label="全局刷卷总览">
          <div class="global-overview-head">
            <span>{{ globalOverviewPanel.title }}</span>
          </div>

          <div class="global-overview-grid">
            <article class="overview-block progress-block">
              <div class="overview-copy">
                <div class="overview-heading">
                  <span class="overview-icon progress-icon" aria-hidden="true">
                    <svg viewBox="0 0 20 20">
                      <path d="M4.5 14.75h11" />
                      <path d="M5 10.5 8 7.5l2.5 2.5L15 5.5" />
                    </svg>
                  </span>
                  <span class="overview-label">{{ globalOverviewPanel.progress.label }}</span>
                </div>
                <div class="overview-metric-row">
                  <strong>{{ globalOverviewPanel.progress.value }}</strong>
                  <small>{{ globalOverviewPanel.progress.hint }}</small>
                </div>
              </div>
              <div class="overview-progress-track" aria-hidden="true">
                <span :style="{ width: `${globalOverviewPanel.progress.percent}%` }"></span>
              </div>
            </article>

            <article class="overview-block diagnosis-block">
              <div class="overview-copy">
                <div class="overview-heading">
                  <span class="overview-icon diagnosis-icon" aria-hidden="true">
                    <svg viewBox="0 0 20 20">
                      <path d="M10 2.5 3.5 6v8L10 17.5 16.5 14V6L10 2.5Z" />
                      <circle cx="10" cy="10" r="2.2" />
                    </svg>
                  </span>
                  <span class="overview-label">{{ globalOverviewPanel.diagnosis.label }}</span>
                </div>
                <div class="overview-metric-row">
                  <strong class="is-danger">{{ globalOverviewPanel.diagnosis.value }}</strong>
                </div>
                <p>{{ globalOverviewPanel.diagnosis.detail }}</p>
              </div>
            </article>

            <article class="overview-block accumulation-block">
              <div class="overview-copy">
                <div class="overview-heading">
                  <span class="overview-icon accumulation-icon" aria-hidden="true">
                    <svg viewBox="0 0 20 20">
                      <path d="M5.25 5.25h9.5v9.5h-9.5z" />
                      <path d="M7.5 10h5" />
                      <path d="M10 7.5v5" />
                    </svg>
                  </span>
                  <span class="overview-label">{{ globalOverviewPanel.accumulation.label }}</span>
                </div>
                <div class="overview-metric-row">
                  <strong>{{ globalOverviewPanel.accumulation.value }}</strong>
                </div>
              </div>
              <div class="overview-substats">
                <small>{{ globalOverviewPanel.accumulation.objectiveText }}</small>
                <small>{{ globalOverviewPanel.accumulation.subjectiveText }}</small>
              </div>
            </article>
          </div>
        </section>

        <section class="campaign-shell">
          <aside class="year-sidebar">
            <div class="sidebar-header">
              <span class="eyebrow muted">年份导航</span>
              <h3>历年真题卷</h3>
            </div>
            <div class="year-nav-shell">
              <div v-if="yearCards.length" class="year-nav-scroll">
                <div class="year-nav">
                  <button
                    v-for="item in yearCards"
                    :key="item.year"
                    type="button"
                    class="year-nav-item"
                    :class="[item.status ? `status-${item.status.tone}` : 'idle', { active: item.year === selectedYear }]"
                    @click="updateSelectedYear(item.year)"
                  >
                    <div class="year-nav-copy">
                      <div class="year-nav-heading">
                        <strong>{{ item.year }}</strong>
                        <span v-if="item.status" class="status-tag" :class="item.status.tone">{{ item.status.label }}</span>
                      </div>
                    </div>
                    <div
                      class="year-nav-ring"
                      :style="{ background: `conic-gradient(${item.ringColor} 0 ${item.scoreRingPercent}%, rgba(148, 163, 184, 0.18) ${item.scoreRingPercent}% 100%)` }"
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
            <section class="hero-panel">
              <div class="hero-copy">
                <span class="eyebrow">当前聚焦</span>
                <h2>{{ selectedYear }} 年真题模拟</h2>
                <p v-if="selectedYearSummary">{{ selectedYearSummary }}</p>
                <div class="hero-tags">
                  <span v-if="selectedYearCard?.status" class="status-tag" :class="selectedYearCard.status.tone">{{ selectedYearCard.status.label }}</span>
                  <span v-if="recommendation.year === selectedYear" class="status-tag active">建议优先</span>
                </div>
                <div v-if="heroBannerVisible" class="hero-banner" :class="{ 'is-updating': heroBannerActionMode === 'view_result', 'is-review-ready': heroBannerActionMode === 'review' }">
                  <div class="hero-banner-copy">
                    <span v-if="heroBannerStateLabel" class="hero-banner-state">{{ heroBannerStateLabel }}</span>
                    <p>{{ heroBannerText }}</p>
                  </div>
                  <button type="button" class="btn primary" :disabled="creating || !selectedYearCard" @click="handleHeroBannerAction">
                    {{ creating ? '正在创建考试...' : heroBannerActionLabel }}
                  </button>
                </div>
                <p v-if="actionErrorText" class="error-text">{{ actionErrorText }}</p>
                <div class="launch-checklist">
                  <span v-for="item in launchChecklist" :key="item">{{ item }}</span>
                </div>
                <div class="hero-focus-grid">
                  <article v-for="item in selectedYearFocusFacts" :key="item.label" class="hero-focus-card">
                    <span>{{ item.label }}</span>
                    <strong>{{ item.value }}</strong>
                    <p>{{ item.detail }}</p>
                  </article>
                </div>
              </div>
            </section>

            <section class="dashboard-panel">
              <div class="section-copy">
                <span class="eyebrow muted">数据看板</span>
                <h3>本年数据概览</h3>
              </div>

              <div v-if="statsLoading && !analyticsReady" class="state dashboard-state">正在汇总模考数据...</div>
              <div v-else-if="statsErrorText && !analyticsReady" class="state error dashboard-state">
                <strong>数据看板暂时不可用</strong>
                <p>{{ statsErrorText }}</p>
              </div>
              <div v-else class="dashboard-grid">
                <article v-for="item in dashboardStats" :key="item.label" class="stat-card" :class="[item.tone, `chip-${String(item.chip || '').toLowerCase()}`]">
                  <div class="stat-card-top">
                    <span>{{ item.label }}</span>
                    <em>{{ item.chip }}</em>
                  </div>
                  <strong>{{ item.value }}</strong>
                  <p>{{ item.detail }}</p>
                </article>
              </div>
            </section>

            <section class="records-panel task-panel">
              <div class="section-copy">
                <span class="eyebrow muted">历史记录</span>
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
                          <strong>真题模考</strong>
                        </div>
                        <p>{{ item.displayDescription }}</p>
                        <p v-if="item.durationText">{{ item.durationText }}</p>
                        <p v-if="item.durationReasonSummary">{{ item.durationReasonSummary }}</p>
                      </div>
                      <div class="task-metrics timeline-metrics">
                        <div v-if="item.finalScoreReady" class="record-metric metric-total"><span>总分</span><strong>{{ formatScore(item.finalTotalScore, item.finalTotalPossible) }}</strong></div>
                        <div class="record-metric metric-objective"><span>客观题</span><strong>{{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</strong></div>
                        <div class="record-metric metric-subjective"><span>主观题</span><strong>{{ formatScore(item.subjectiveAwardedScore, item.subjectiveTotalScore) }}</strong></div>
                        <div class="record-metric metric-duration"><span>耗时</span><strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong></div>
                      </div>
                      <div class="task-actions">
                        <button type="button" class="btn secondary small" @click="openHistoryResult(item)">{{ item.resultActionLabel }}</button>
                        <button type="button" class="btn ghost small" @click="openHistoryReview(item)">{{ item.reviewActionLabel }}</button>
                      </div>
                    </article>
                  </template>
                  <article v-else-if="historyHydratedOnce" class="task-item empty-task">
                    <div class="task-main">
                      <div class="task-heading">
                        <strong>{{ selectedYear }} 年还没有形成复盘档案</strong>
                      </div>
                      <p>完成这年的模考并进入复盘后，结果档案会收录在这里。</p>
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
  --text-strong: #0f172a;
  --text-body: #475569;
  --text-muted: #64748b;
  --panel-bg: rgba(255, 255, 255, 0.78);
  --panel-border: rgba(255, 255, 255, 0.78);
  --primary: #2563eb;
  --primary-dark: #1d4ed8;
  --shadow-sm: 0 18px 42px rgba(15, 23, 42, 0.055);
  --shadow-md: 0 28px 60px rgba(15, 23, 42, 0.085);
  display: grid;
  gap: 1.4rem;
  padding: 0.5rem 0 1rem;
  color: var(--text-body);
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.12), transparent 24%),
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.32), transparent 30%),
    linear-gradient(180deg, #f8fafc 0%, #f1f5f9 38%, #f8fafc 100%);
}

.module-head {
  border: 1px solid rgba(255, 255, 255, 0.86);
  border-radius: 24px;
  padding: 1.05rem 1.12rem;
  background:
    radial-gradient(circle at top right, rgba(59, 130, 246, 0.14), transparent 30%),
    linear-gradient(135deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  box-shadow: var(--shadow-sm);
  backdrop-filter: blur(18px);
}

.module-eyebrow {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  padding: 0.28rem 0.68rem;
  border-radius: 999px;
  background: linear-gradient(135deg, rgba(219, 234, 254, 0.94), rgba(224, 231, 255, 0.88));
  color: #1d4ed8;
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.03em;
}

.module-head h2 {
  margin: 0.46rem 0 0;
  color: var(--text-strong);
  font-size: 1.34rem;
}

.module-head p {
  margin: 0.5rem 0 0;
  color: var(--text-body);
  line-height: 1.62;
}

.campaign-shell {
  display: grid;
  grid-template-columns: minmax(260px, 288px) minmax(0, 1fr);
  gap: 1.25rem;
  align-items: start;
}

.campaign-main {
  display: grid;
  gap: 1.25rem;
}

.global-overview-panel,
.year-sidebar,
.hero-panel,
.dashboard-panel,
.task-panel,
.login-hero {
  border: 1px solid var(--panel-border);
  border-radius: 28px;
  background: var(--panel-bg);
  box-shadow: var(--shadow-sm);
  backdrop-filter: blur(22px);
}

.year-sidebar,
.dashboard-panel,
.task-panel,
.login-hero {
  padding: 1.2rem;
}

.global-overview-panel {
  position: relative;
  overflow: hidden;
  padding: 1rem 1.1rem 1.08rem;
  border-radius: 24px;
  background:
    radial-gradient(circle at top left, rgba(255, 255, 255, 0.9), transparent 26%),
    radial-gradient(circle at 90% 10%, rgba(191, 219, 254, 0.34), transparent 24%),
    linear-gradient(135deg, rgba(248, 250, 252, 0.96) 0%, rgba(255, 255, 255, 0.9) 40%, rgba(239, 246, 255, 0.92) 100%);
  border-color: rgba(255, 255, 255, 0.86);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 8px 30px rgba(15, 23, 42, 0.04);
  display: grid;
  gap: 0.84rem;
  margin-bottom: 0.26rem;
}

.global-overview-panel::after {
  content: '';
  position: absolute;
  inset: 1px;
  border-radius: inherit;
  border: 1px solid rgba(255, 255, 255, 0.62);
  pointer-events: none;
}

.global-overview-head span {
  display: inline-flex;
  align-items: center;
  padding: 0.28rem 0.6rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.64);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.82);
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: #334155;
}

.global-overview-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.overview-block {
  position: relative;
  padding: 0.35rem 1.05rem 0.24rem;
  display: grid;
  gap: 0.86rem;
  z-index: 0;
}

.overview-block + .overview-block {
  border-left: 1px solid rgba(255, 255, 255, 0.75);
}

.overview-copy {
  display: grid;
  gap: 0.44rem;
}

.overview-heading {
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
  min-width: 0;
}

.overview-label {
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.01em;
  color: #475569;
}

.overview-metric-row {
  display: flex;
  align-items: baseline;
  gap: 0.45rem;
  min-width: 0;
}

.overview-metric-row strong {
  font-size: clamp(1.34rem, 2vw, 1.64rem);
  line-height: 1;
  letter-spacing: -0.04em;
  font-weight: 800;
  background: linear-gradient(90deg, #2563eb 0%, #4f46e5 100%);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.overview-metric-row small,
.overview-copy p,
.overview-substats small {
  font-size: 0.77rem;
  color: #64748b;
  line-height: 1.45;
}

.overview-copy p {
  margin: 0;
}

.overview-progress-track {
  height: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(226, 232, 240, 0.72);
  box-shadow: inset 0 1px 2px rgba(148, 163, 184, 0.16);
}

.overview-progress-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #3b82f6 0%, #2563eb 45%, #4f46e5 100%);
  box-shadow: 0 0 18px rgba(59, 130, 246, 0.28);
}

.overview-icon {
  width: 2rem;
  height: 2rem;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.7);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.75),
    0 8px 18px rgba(148, 163, 184, 0.12);
  color: #1d4ed8;
}

.overview-icon svg {
  width: 14px;
  height: 14px;
  stroke: currentColor;
  stroke-width: 1.7;
  fill: none;
}

.progress-block {
  --overview-accent: linear-gradient(90deg, #2563eb 0%, #4f46e5 100%);
}

.diagnosis-block {
  --overview-accent: linear-gradient(90deg, #f97316 0%, #ef4444 100%);
}

.accumulation-block {
  --overview-accent: linear-gradient(90deg, #0f766e 0%, #2563eb 100%);
}

.progress-block .overview-icon {
  background: linear-gradient(135deg, rgba(219, 234, 254, 0.96) 0%, rgba(224, 231, 255, 0.92) 100%);
}

.diagnosis-block .overview-icon {
  background: linear-gradient(135deg, rgba(255, 237, 213, 0.98) 0%, rgba(254, 226, 226, 0.94) 100%);
  color: #ea580c;
}

.accumulation-block .overview-icon {
  background: linear-gradient(135deg, rgba(204, 251, 241, 0.94) 0%, rgba(219, 234, 254, 0.94) 100%);
  color: #0f766e;
}

.overview-block .overview-metric-row strong {
  background: var(--overview-accent, linear-gradient(90deg, #2563eb 0%, #4f46e5 100%));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.overview-metric-row .is-danger {
  text-shadow: 0 6px 18px rgba(249, 115, 22, 0.14);
}

.overview-substats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem;
}

.overview-substats small {
  padding: 0.46rem 0.62rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.54);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7);
}

.year-sidebar {
  position: sticky;
  top: 1.5rem;
  align-self: start;
  max-height: calc(100vh - 3rem);
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 1rem;
  overflow: hidden;
  background:
    radial-gradient(circle at top left, rgba(191, 219, 254, 0.34), transparent 28%),
    linear-gradient(180deg, rgba(248, 250, 252, 0.92) 0%, rgba(241, 245, 249, 0.88) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 20px 42px rgba(15, 23, 42, 0.055);
}

.sidebar-header,
.section-copy,
.login-hero-copy {
  display: grid;
  gap: 0.42rem;
}

.section-copy h3,
.sidebar-header h3,
.login-hero-copy h2 {
  margin: 0;
  color: var(--text-strong);
}

.section-copy h3,
.sidebar-header h3 {
  font-size: 1.28rem;
}

.section-copy p,
.sidebar-header p,
.hero-copy p,
.hero-focus-card p,
.task-main p,
.login-hero-copy p,
.state p {
  margin: 0;
  color: var(--text-body);
  line-height: 1.68;
}

.login-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) auto;
  gap: 1rem;
  align-items: center;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.16), transparent 30%),
    radial-gradient(circle at right center, rgba(79, 70, 229, 0.1), transparent 28%),
    linear-gradient(135deg, #ffffff 0%, #f8fbff 54%, #edf4ff 100%);
}

.login-hero-copy h2 {
  font-size: clamp(2rem, 4vw, 3rem);
  line-height: 1;
}

.login-hero-actions {
  display: grid;
  gap: 0.85rem;
  justify-items: start;
}

.hero-panel {
  display: grid;
  gap: 1.35rem;
  padding: 1.55rem;
  background:
    radial-gradient(circle at top left, rgba(125, 211, 252, 0.18), transparent 30%),
    radial-gradient(circle at 88% 18%, rgba(165, 180, 252, 0.18), transparent 28%),
    linear-gradient(135deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.88) 55%, rgba(238, 242, 255, 0.88) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 22px 52px rgba(37, 99, 235, 0.08);
}

.hero-copy {
  display: grid;
  gap: 1rem;
  align-content: start;
}

.hero-copy h2 {
  margin: 0;
  color: var(--text-strong);
  font-size: clamp(2.25rem, 4vw, 3.7rem);
  line-height: 1.08;
  letter-spacing: -0.055em;
  max-width: 100%;
  white-space: normal;
  text-wrap: balance;
  padding-bottom: 0.08em;
  background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #4338ca 100%);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.hero-tags,
.launch-checklist,
.login-feature-list,
.actions,
.task-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}

.launch-checklist span,
.login-feature-list span {
  display: inline-flex;
  align-items: center;
  padding: 0.52rem 0.82rem;
  border-radius: 999px;
  border: 1px solid rgba(219, 234, 254, 0.92);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.84) 0%, rgba(239, 246, 255, 0.72) 100%);
  color: #1e3a8a;
  font-size: 0.79rem;
  font-weight: 700;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 8px 16px rgba(148, 163, 184, 0.08);
}

.hero-focus-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.8rem;
}

.hero-focus-card {
  padding: 0.95rem 1rem;
  display: grid;
  gap: 0.28rem;
  border-radius: 22px;
  border: 1px solid rgba(255, 255, 255, 0.78);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.78) 0%, rgba(248, 250, 252, 0.72) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.72),
    0 10px 24px rgba(148, 163, 184, 0.08);
}

.hero-focus-card span,
.stat-card-top span,
.task-metrics span {
  color: var(--text-muted);
  font-size: 0.74rem;
  font-weight: 700;
}

.hero-focus-card strong,
.task-main strong,
.task-metrics strong,
.year-nav-heading strong {
  color: var(--text-strong);
}

.hero-focus-card strong {
  font-size: 1.28rem;
  line-height: 1;
  letter-spacing: -0.04em;
}

.hero-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 1rem 1.04rem;
  border-radius: 22px;
  border: 1px solid rgba(191, 219, 254, 0.72);
  background:
    radial-gradient(circle at top left, rgba(255, 255, 255, 0.82), transparent 28%),
    linear-gradient(180deg, rgba(239, 246, 255, 0.96) 0%, rgba(232, 244, 255, 0.92) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 14px 28px rgba(96, 165, 250, 0.09);
}

.hero-banner-copy {
  display: grid;
  gap: 0.4rem;
  min-width: 0;
  flex: 1 1 auto;
}

.hero-banner-state {
  width: fit-content;
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.26rem 0.58rem;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.01em;
  background: linear-gradient(90deg, rgba(219, 234, 254, 0.98) 0%, rgba(224, 231, 255, 0.96) 100%);
  color: #1d4ed8;
  border: 1px solid rgba(255, 255, 255, 0.78);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
}

.hero-banner.is-updating {
  border-color: rgba(96, 165, 250, 0.58);
  background:
    linear-gradient(180deg, rgba(239, 246, 255, 0.98) 0%, rgba(232, 244, 255, 0.94) 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.82);
}

.hero-banner.is-review-ready {
  border-color: rgba(129, 140, 248, 0.38);
  background:
    radial-gradient(circle at right center, rgba(224, 231, 255, 0.72), transparent 28%),
    linear-gradient(180deg, rgba(245, 247, 255, 0.98) 0%, rgba(238, 242, 255, 0.96) 100%);
  box-shadow:
    0 16px 30px rgba(99, 102, 241, 0.08),
    inset 0 1px 0 rgba(255, 255, 255, 0.82);
}

.hero-banner.is-review-ready .hero-banner-state {
  background: rgba(224, 231, 255, 0.98);
  color: #4338ca;
}

.hero-banner p {
  margin: 0;
  color: #1d4ed8;
  line-height: 1.65;
  font-weight: 600;
}

.hero-banner .btn {
  flex-shrink: 0;
}

.dashboard-panel {
  display: grid;
  gap: 1rem;
  background:
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.18), transparent 28%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.9) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 18px 40px rgba(15, 23, 42, 0.05);
}

.dashboard-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.85rem;
}

.stat-card {
  padding: 1rem 1.02rem;
  display: grid;
  gap: 0.34rem;
  border-radius: 22px;
  border: 1px solid rgba(255, 255, 255, 0.72);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(248, 250, 252, 0.84) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 10px 26px rgba(15, 23, 42, 0.045);
  transition: transform 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}

.stat-card:hover {
  transform: translateY(-3px);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 18px 34px rgba(15, 23, 42, 0.08);
}

.stat-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.stat-card-top em {
  display: inline-flex;
  align-items: center;
  padding: 0.3rem 0.54rem;
  border-radius: 999px;
  font-style: normal;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.02em;
  border: 1px solid rgba(255, 255, 255, 0.7);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.74);
}

.stat-card strong {
  color: var(--text-strong);
  font-size: clamp(1.8rem, 2.4vw, 2.3rem);
  line-height: 0.98;
  letter-spacing: -0.05em;
  font-weight: 800;
}

.stat-card.chip-average em {
  background: linear-gradient(90deg, rgba(219, 234, 254, 0.96) 0%, rgba(224, 231, 255, 0.96) 100%);
  color: #3730a3;
}

.stat-card.chip-top em {
  background: linear-gradient(90deg, rgba(209, 250, 229, 0.96) 0%, rgba(204, 251, 241, 0.96) 100%);
  color: #0f766e;
}

.stat-card.chip-pace em {
  background: linear-gradient(90deg, rgba(254, 240, 138, 0.88) 0%, rgba(253, 230, 138, 0.86) 100%);
  color: #92400e;
}

.stat-card.chip-accuracy em {
  background: linear-gradient(90deg, rgba(243, 232, 255, 0.96) 0%, rgba(224, 231, 255, 0.96) 100%);
  color: #6d28d9;
}

.task-panel {
  display: grid;
  gap: 1rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(249, 250, 251, 0.9) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 16px 38px rgba(15, 23, 42, 0.05);
}

.records-panel {
  gap: 1.1rem;
}

.tab-panel {
  display: grid;
  gap: 0.9rem;
}

.year-nav {
  display: grid;
  gap: 0.82rem;
}

.year-nav-shell {
  position: relative;
  min-height: 0;
}

.year-nav-shell::before,
.year-nav-shell::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  height: 18px;
  pointer-events: none;
  z-index: 1;
}

.year-nav-shell::before {
  top: 0;
  border-top: 1px solid rgba(148, 163, 184, 0.1);
  background: linear-gradient(180deg, rgba(247, 250, 255, 0.98) 0%, rgba(247, 250, 255, 0) 100%);
}

.year-nav-shell::after {
  bottom: 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.1);
  background: linear-gradient(0deg, rgba(247, 250, 255, 0.98) 0%, rgba(247, 250, 255, 0) 100%);
}

.year-nav-scroll {
  max-height: calc(100vh - 210px);
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 0.25rem 0.35rem 0.35rem 0;
  margin-right: -0.35rem;
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.35) transparent;
}

.year-nav-scroll::-webkit-scrollbar {
  width: 6px;
}

.year-nav-scroll::-webkit-scrollbar-track {
  background: transparent;
}

.year-nav-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.3);
}

.year-nav-scroll:hover::-webkit-scrollbar-thumb {
  background: rgba(100, 116, 139, 0.42);
}

.task-list {
  display: grid;
  gap: 0.8rem;
}

.year-nav-item {
  position: relative;
  overflow: hidden;
  padding: 0.9rem 0.95rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  text-align: left;
  border: 1px solid rgba(255, 255, 255, 0.74);
  border-radius: 22px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.84) 0%, rgba(248, 250, 252, 0.82) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 10px 22px rgba(15, 23, 42, 0.04);
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}

.year-nav-item::before {
  content: '';
  position: absolute;
  top: 14px;
  bottom: 14px;
  left: 10px;
  width: 5px;
  border-radius: 999px;
  background: linear-gradient(180deg, rgba(59, 130, 246, 0.95) 0%, rgba(79, 70, 229, 0.95) 100%);
  opacity: 0;
  transform: scaleY(0.7);
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.year-nav-item:hover,
.btn:hover:not(:disabled) {
  transform: translateY(-2px);
}

.year-nav-item:hover {
  border-color: rgba(191, 219, 254, 0.78);
  box-shadow: 0 18px 32px rgba(15, 23, 42, 0.08);
}

.year-nav-item.active {
  border-color: rgba(191, 219, 254, 0.98);
  background:
    radial-gradient(circle at top left, rgba(219, 234, 254, 0.88), transparent 45%),
    linear-gradient(180deg, rgba(239, 246, 255, 0.96) 0%, rgba(244, 247, 255, 0.98) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.86),
    0 22px 40px rgba(37, 99, 235, 0.14);
}

.year-nav-item.active::before {
  opacity: 1;
  transform: scaleY(1);
}

.year-nav-item.idle {
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.86) 0%, rgba(241, 245, 249, 0.84) 100%);
}

.year-nav-heading,
.task-heading {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.year-nav-copy {
  display: grid;
  gap: 0.34rem;
  padding-left: 0.55rem;
}

.year-nav-heading {
  flex-wrap: wrap;
}

.year-nav-heading strong {
  font-size: 1.18rem;
  line-height: 1;
}

.year-nav-ring {
  width: 62px;
  height: 62px;
  padding: 4px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  border-radius: 999px;
}

.year-nav-ring span {
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  border-radius: 999px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 252, 0.96) 100%);
  color: var(--text-strong);
  font-size: 0.68rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.74);
}

.task-item {
  padding: 1rem 1rem;
  display: grid;
  grid-template-columns: minmax(0, 1.18fr) auto auto;
  gap: 0.92rem;
  align-items: center;
  border: 1px solid rgba(255, 255, 255, 0.72);
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.78) 0%, rgba(248, 250, 252, 0.7) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.8),
    0 8px 22px rgba(15, 23, 42, 0.04);
  transition: background 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.task-list > .task-item:last-child {
  border-bottom: 1px solid rgba(255, 255, 255, 0.72);
}

.task-item:hover {
  transform: translateY(-1px);
  border-color: rgba(219, 234, 254, 0.88);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.72) 0%, rgba(248, 250, 252, 0.84) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.8),
    0 14px 28px rgba(15, 23, 42, 0.055);
}

.timeline-item {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 1.2rem;
}

.empty-task {
  color: var(--text-body);
}

.task-alert {
  border-bottom-color: rgba(248, 113, 113, 0.3);
  background: linear-gradient(90deg, rgba(254, 242, 242, 0.78) 0%, rgba(255, 255, 255, 0) 72%);
}

.placeholder-item {
  background: linear-gradient(90deg, rgba(241, 245, 249, 0.72) 0%, rgba(255, 255, 255, 0) 72%);
}

.task-main {
  display: grid;
  gap: 0.42rem;
  min-width: 0;
}

.task-main strong {
  font-size: 1.08rem;
  letter-spacing: -0.03em;
}

.timeline-item .task-main {
  flex: 1 1 380px;
  min-width: 320px;
}

.task-heading {
  flex-wrap: wrap;
}

.task-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.75rem;
}

.task-metrics div {
  padding: 0.5rem 0.7rem;
  display: grid;
  gap: 0.22rem;
  border: 1px solid rgba(255, 255, 255, 0.75);
  border-radius: 16px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.74) 0%, rgba(248, 250, 252, 0.6) 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
}

.record-metric {
  position: relative;
  overflow: hidden;
}

.task-metrics strong {
  font-size: 0.98rem;
  letter-spacing: -0.03em;
}

.timeline-metrics {
  flex: 0 0 auto;
  min-width: 370px;
  align-items: center;
  justify-items: start;
}

.metric-total {
  padding: 0.7rem 0.85rem;
  background:
    radial-gradient(circle at top left, rgba(219, 234, 254, 0.58), transparent 45%),
    linear-gradient(135deg, rgba(239, 246, 255, 0.96) 0%, rgba(224, 231, 255, 0.9) 100%) !important;
  border-color: rgba(191, 219, 254, 0.92) !important;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 12px 24px rgba(59, 130, 246, 0.12) !important;
}

.metric-total span {
  color: #1d4ed8;
}

.metric-total strong {
  font-size: 1.18rem;
  font-weight: 800;
  letter-spacing: -0.05em;
  background: linear-gradient(90deg, #2563eb 0%, #4338ca 100%);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.metric-objective strong,
.metric-subjective strong,
.metric-duration strong {
  color: #0f172a;
}

.metric-duration {
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.78) 0%, rgba(241, 245, 249, 0.68) 100%) !important;
}

.task-actions {
  justify-content: flex-end;
  align-items: center;
}

.timeline-item .task-actions {
  flex: 0 0 auto;
  min-width: 148px;
  margin-left: auto;
}

.eyebrow,
.status-tag {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 800;
}

.eyebrow {
  width: fit-content;
  padding: 0.3rem 0.58rem;
  background: linear-gradient(90deg, rgba(219, 234, 254, 0.94) 0%, rgba(224, 231, 255, 0.9) 100%);
  color: var(--primary-dark);
  border: 1px solid rgba(255, 255, 255, 0.74);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
}

.eyebrow.muted {
  background: linear-gradient(90deg, rgba(248, 250, 252, 0.94) 0%, rgba(241, 245, 249, 0.92) 100%);
  color: #475569;
}

.status-tag {
  padding: 0.3rem 0.62rem;
  border: 1px solid rgba(255, 255, 255, 0.74);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.74);
}

.status-tag.active {
  background: linear-gradient(90deg, rgba(219, 234, 254, 0.96) 0%, rgba(224, 231, 255, 0.94) 100%);
  color: #1d4ed8;
}

.status-tag.processing {
  background: linear-gradient(90deg, rgba(219, 234, 254, 0.96) 0%, rgba(224, 231, 255, 0.94) 100%);
  color: #1d4ed8;
}

.status-tag.review {
  background: linear-gradient(90deg, rgba(255, 237, 213, 0.98) 0%, rgba(254, 226, 226, 0.94) 100%);
  color: #c2410c;
}

.state {
  padding: 1rem 1.05rem;
  border-radius: 20px;
  border: 1px dashed rgba(148, 163, 184, 0.28);
  background: rgba(248, 250, 252, 0.86);
  color: var(--text-body);
}

.state strong {
  display: block;
  margin-bottom: 0.35rem;
  color: var(--text-strong);
}

.sidebar-empty,
.dashboard-state {
  min-height: 108px;
  display: grid;
  place-items: center;
  text-align: center;
}

.state.error,
.error-text {
  color: #b91c1c;
}

.error-text {
  margin: 0;
  font-size: 0.84rem;
  font-weight: 700;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  border: 1px solid transparent;
  padding: 0.76rem 1.08rem;
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
  letter-spacing: -0.01em;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease, background 0.2s ease, color 0.2s ease;
}

.btn.primary {
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 52%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.3),
    0 16px 30px rgba(37, 99, 235, 0.26);
}

.btn.secondary {
  border-color: rgba(226, 232, 240, 0.88);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  color: var(--text-strong);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 10px 20px rgba(148, 163, 184, 0.08);
}

.btn.ghost {
  border-color: rgba(191, 219, 254, 0.78);
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.84) 0%, rgba(224, 231, 255, 0.74) 100%);
  color: var(--primary-dark);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 10px 20px rgba(96, 165, 250, 0.1);
}

.btn.small {
  padding: 0.5rem 0.78rem;
  font-size: 0.76rem;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  box-shadow: none;
}

@media (max-width: 1240px) {
  .campaign-shell {
    grid-template-columns: 1fr;
  }

  .year-sidebar {
    position: static;
    max-height: none;
  }

  .year-nav-shell::before,
  .year-nav-shell::after {
    display: none;
  }

  .year-nav-scroll {
    max-height: none;
    overflow: visible;
    padding-right: 0;
    margin-right: 0;
    scrollbar-width: auto;
  }
}

@media (max-width: 940px) {
  .global-overview-grid,
  .dashboard-grid,
  .hero-focus-grid {
    grid-template-columns: 1fr;
  }

  .hero-banner,
  .task-item {
    grid-template-columns: 1fr;
  }

  .hero-banner {
    flex-direction: column;
    align-items: flex-start;
  }

  .task-actions {
    justify-content: flex-start;
  }

  .timeline-item {
    flex-wrap: wrap;
  }

  .timeline-item .task-actions {
    margin-left: 0;
  }

  .overview-block {
    padding: 0.1rem 0;
  }

  .overview-block + .overview-block {
    border-left: 0;
    border-top: 1px solid rgba(226, 232, 240, 0.72);
    margin-top: 0.7rem;
    padding-top: 0.8rem;
  }
}

@media (max-width: 720px) {
  .mock-exam-view {
    gap: 1rem;
  }

  .global-overview-panel,
  .year-sidebar,
  .dashboard-panel,
  .task-panel,
  .login-hero,
  .hero-panel {
    padding: 1rem;
    border-radius: 24px;
  }

  .login-hero {
    grid-template-columns: 1fr;
  }

  .dashboard-grid {
    grid-template-columns: 1fr;
  }

  .task-metrics {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .hero-copy h2,
  .login-hero-copy h2 {
    font-size: clamp(1.9rem, 8vw, 2.5rem);
  }

  .overview-substats {
    grid-template-columns: 1fr;
    gap: 0.25rem;
  }

  .launch-checklist span,
  .login-feature-list span,
  .actions > *,
  .task-actions > * {
    width: 100%;
    justify-content: center;
  }
}
</style>
