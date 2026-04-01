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
      <h2>整卷模拟</h2>
      <p>按年份开启整卷真题模拟，支持中断恢复、成绩查看与考后复盘。</p>
    </header>

    <section v-if="!isLoggedIn" class="login-hero">
      <div class="login-hero-copy">
        <span class="eyebrow">整卷模拟</span>
        <h2>登录后开始整卷模考</h2>
        <p>保存模考进度、历史记录与复盘数据。</p>
      </div>
      <div class="login-hero-actions">
        <div class="login-feature-list">
          <span v-for="item in launchChecklist" :key="item">{{ item }}</span>
        </div>
        <button type="button" class="btn primary" @click="openLoginDialog">立即登录</button>
      </div>
    </section>

    <template v-else>
        <section class="global-overview-panel" aria-label="全局刷卷总览">
          <div class="global-overview-head">
            <span>{{ globalOverviewPanel.title }}</span>
          </div>

          <div class="global-overview-grid">
            <article class="overview-block">
              <div class="overview-copy">
                <span class="overview-label">{{ globalOverviewPanel.progress.label }}</span>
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
                <span class="overview-label">{{ globalOverviewPanel.diagnosis.label }}</span>
                <div class="overview-metric-row">
                  <span class="overview-icon" aria-hidden="true">
                    <svg viewBox="0 0 20 20">
                      <path d="M10 2.5 3.5 6v8L10 17.5 16.5 14V6L10 2.5Z" />
                      <circle cx="10" cy="10" r="2.2" />
                    </svg>
                  </span>
                  <strong class="is-danger">{{ globalOverviewPanel.diagnosis.value }}</strong>
                </div>
                <p>{{ globalOverviewPanel.diagnosis.detail }}</p>
              </div>
            </article>

            <article class="overview-block accumulation-block">
              <div class="overview-copy">
                <span class="overview-label">{{ globalOverviewPanel.accumulation.label }}</span>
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
                    :class="[item.status?.tone || 'idle', { active: item.year === selectedYear }]"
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
              <div v-else class="state sidebar-empty">年份目录还在准备中，稍后会在这里显示可切换年份。</div>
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
                  <span v-if="recommendation.year === selectedYear" class="status-tag active">当前推荐</span>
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
                <article v-for="item in dashboardStats" :key="item.label" class="stat-card" :class="item.tone">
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
                          <strong>整卷模拟</strong>
                        </div>
                        <p>{{ item.displayDescription }}</p>
                      </div>
                      <div class="task-metrics timeline-metrics">
                        <div v-if="item.finalScoreReady"><span>总分</span><strong>{{ formatScore(item.finalTotalScore, item.finalTotalPossible) }}</strong></div>
                        <div><span>客观题</span><strong>{{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</strong></div>
                        <div><span>主观题</span><strong>{{ `${item.subjectiveAnsweredCount}/${item.subjectiveTotalCount}` }}</strong></div>
                        <div><span>耗时</span><strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong></div>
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
                        <strong>{{ selectedYear }} 年还没有已复盘记录</strong>
                      </div>
                      <p>完成并复盘这一年的模考后，历史档案会显示在这里。</p>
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
  --panel-bg: rgba(255, 255, 255, 0.92);
  --panel-border: rgba(148, 163, 184, 0.18);
  --primary: #2563eb;
  --primary-dark: #1d4ed8;
  --shadow-sm: 0 14px 34px rgba(15, 23, 42, 0.06);
  --shadow-md: 0 24px 48px rgba(15, 23, 42, 0.08);
  display: grid;
  gap: 1.4rem;
  padding: 0.35rem 0 0.85rem;
  color: var(--text-body);
}

.module-head {
  border: 1px solid var(--panel-border);
  border-radius: 24px;
  padding: 1rem 1.08rem;
  background:
    radial-gradient(circle at top right, rgba(37, 99, 235, 0.08), transparent 30%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 252, 0.95) 100%);
  box-shadow: var(--shadow-sm);
}

.module-head h2 {
  margin: 0;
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
  backdrop-filter: blur(18px);
}

.year-sidebar,
.dashboard-panel,
.task-panel,
.login-hero {
  padding: 1.2rem;
}

.global-overview-panel {
  padding: 0.85rem 1rem 0.95rem;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.98);
  border-color: rgba(226, 232, 240, 0.8);
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.04);
  backdrop-filter: none;
  display: grid;
  gap: 0.72rem;
  margin-bottom: 0.2rem;
}

.global-overview-head span {
  display: inline-flex;
  align-items: center;
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: #475569;
}

.global-overview-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.overview-block {
  padding: 0.15rem 1rem 0.1rem;
  display: grid;
  gap: 0.68rem;
}

.overview-block + .overview-block {
  border-left: 1px solid rgba(226, 232, 240, 0.72);
}

.overview-copy {
  display: grid;
  gap: 0.28rem;
}

.overview-label {
  font-size: 0.72rem;
  font-weight: 700;
  color: #64748b;
}

.overview-metric-row {
  display: flex;
  align-items: baseline;
  gap: 0.45rem;
  min-width: 0;
}

.overview-metric-row strong {
  color: #0f172a;
  font-size: 1.22rem;
  line-height: 1.05;
  letter-spacing: -0.02em;
}

.overview-metric-row small,
.overview-copy p,
.overview-substats small {
  font-size: 0.76rem;
  color: #64748b;
  line-height: 1.45;
}

.overview-copy p {
  margin: 0;
}

.overview-progress-track {
  height: 4px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(226, 232, 240, 0.9);
}

.overview-progress-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #3b82f6 0%, #2563eb 100%);
}

.overview-icon {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: rgba(254, 242, 242, 0.98);
  color: #dc2626;
}

.overview-icon svg {
  width: 12px;
  height: 12px;
  stroke: currentColor;
  stroke-width: 1.7;
  fill: none;
}

.overview-metric-row .is-danger {
  color: #dc2626;
}

.overview-substats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem;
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
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.12), transparent 34%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(247, 250, 255, 0.94) 100%);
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
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.18), transparent 30%),
    radial-gradient(circle at 88% 18%, rgba(79, 70, 229, 0.14), transparent 28%),
    linear-gradient(135deg, #ffffff 0%, #f8fbff 55%, #edf4ff 100%);
  box-shadow: 0 28px 56px rgba(37, 99, 235, 0.1);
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
  line-height: 0.95;
  letter-spacing: -0.045em;
  max-width: 100%;
  white-space: nowrap;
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
  border: 1px solid rgba(191, 219, 254, 0.68);
  background: rgba(255, 255, 255, 0.78);
  color: #1e3a8a;
  font-size: 0.79rem;
  font-weight: 700;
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
  background: rgba(255, 255, 255, 0.76);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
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
}

.hero-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.95rem 1rem;
  border-radius: 20px;
  border: 1px solid rgba(147, 197, 253, 0.52);
  background: rgba(239, 246, 255, 0.96);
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
  background: rgba(219, 234, 254, 0.96);
  color: #1d4ed8;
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
  color: #1e40af;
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
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.2), transparent 28%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(247, 250, 255, 0.96) 100%);
}

.dashboard-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.85rem;
}

.stat-card {
  padding: 1rem 1.02rem;
  display: grid;
  gap: 0.28rem;
  border-radius: 22px;
  border: 1px solid rgba(191, 219, 254, 0.4);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 252, 0.96) 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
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
  background: rgba(239, 246, 255, 0.92);
  color: var(--primary-dark);
}

.stat-card strong {
  color: var(--text-strong);
  font-size: clamp(1.8rem, 2.4vw, 2.3rem);
  line-height: 0.98;
  letter-spacing: -0.03em;
}

.stat-card.up em {
  background: rgba(220, 252, 231, 0.9);
  color: #047857;
}

.stat-card.down em {
  background: rgba(254, 226, 226, 0.92);
  color: #b91c1c;
}

.stat-card.flat em {
  background: rgba(241, 245, 249, 0.92);
  color: #475569;
}

.task-panel {
  display: grid;
  gap: 1rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(249, 251, 255, 0.96) 100%);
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
  gap: 0;
}

.year-nav-item {
  padding: 0.9rem 0.95rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  text-align: left;
  border: 1px solid rgba(148, 163, 184, 0.14);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.84);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}

.year-nav-item:hover,
.btn:hover:not(:disabled) {
  transform: translateY(-2px);
}

.year-nav-item:hover {
  border-color: rgba(96, 165, 250, 0.28);
  box-shadow: 0 18px 32px rgba(15, 23, 42, 0.07);
}

.year-nav-item.active {
  border-color: rgba(37, 99, 235, 0.34);
  background:
    radial-gradient(circle at top left, rgba(191, 219, 254, 0.72), transparent 48%),
    linear-gradient(180deg, rgba(229, 238, 255, 0.96) 0%, rgba(241, 246, 255, 0.98) 100%);
  box-shadow: 0 20px 38px rgba(37, 99, 235, 0.14);
}

.year-nav-item.idle {
  background: rgba(248, 250, 252, 0.88);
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
  background: #ffffff;
  color: var(--text-strong);
  font-size: 0.68rem;
  font-weight: 800;
}

.task-item {
  padding: 1rem 0;
  display: grid;
  grid-template-columns: minmax(0, 1.18fr) auto auto;
  gap: 0.92rem;
  align-items: center;
  border: 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  transition: background 0.2s ease, border-color 0.2s ease;
}

.task-list > .task-item:last-child {
  border-bottom: 0;
}

.task-item:hover {
  border-color: rgba(96, 165, 250, 0.3);
  background: rgba(248, 250, 252, 0.72);
}

.timeline-item {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 1.1rem;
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
  gap: 0.35rem;
  min-width: 0;
}

.task-main strong {
  font-size: 1.03rem;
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
  grid-template-columns: repeat(3, minmax(84px, auto));
  gap: 1rem;
}

.task-metrics div {
  padding: 0;
  display: grid;
  gap: 0.22rem;
  border: 0;
  background: transparent;
}

.task-metrics strong {
  font-size: 0.92rem;
}

.timeline-metrics {
  flex: 0 0 auto;
  min-width: 290px;
  align-items: center;
  justify-items: start;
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
  background: rgba(219, 234, 254, 0.9);
  color: var(--primary-dark);
}

.eyebrow.muted {
  background: rgba(241, 245, 249, 0.92);
  color: #475569;
}

.status-tag {
  padding: 0.3rem 0.62rem;
  border: 1px solid transparent;
}

.status-tag.active {
  background: rgba(219, 234, 254, 0.92);
  color: #1d4ed8;
}

.status-tag.processing {
  background: rgba(219, 234, 254, 0.92);
  color: #1d4ed8;
}

.status-tag.review {
  background: rgba(255, 237, 213, 0.96);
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
  border-radius: 18px;
  border: 1px solid transparent;
  padding: 0.72rem 1rem;
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease, background 0.2s ease;
}

.btn.primary {
  background: linear-gradient(180deg, var(--primary) 0%, var(--primary-dark) 100%);
  color: #ffffff;
  box-shadow: 0 14px 28px rgba(37, 99, 235, 0.22);
}

.btn.secondary {
  border-color: rgba(148, 163, 184, 0.22);
  background: rgba(255, 255, 255, 0.96);
  color: var(--text-strong);
}

.btn.ghost {
  border-color: rgba(191, 219, 254, 0.62);
  background: rgba(239, 246, 255, 0.76);
  color: var(--primary-dark);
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
