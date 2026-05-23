<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MockExamResumeConflictDialog from '../components/MockExamResumeConflictDialog.vue'
import ExamWorkspaceIllustration from '../components/workspace/ExamWorkspaceIllustration.vue'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'
import { useMockExamPage } from '../composables/pages/useMockExamPage'
import { normalizeExamCode } from '../router/examRouteContext'
import { buildPracticeLocation, isSpecialPracticeExamEnabled } from '../router/practiceRouteContext'

import ExamCountdownCard from '../components/countdown/ExamCountdownCard.vue'
import MockExamOverviewPanel from '../components/mock-exam/MockExamOverviewPanel.vue'
import MockExamYearSidebar from '../components/mock-exam/MockExamYearSidebar.vue'
import MockExamDashboardPanel from '../components/mock-exam/MockExamDashboardPanel.vue'
import MockExamRecordsPanel from '../components/mock-exam/MockExamRecordsPanel.vue'

const route = useRoute()
const router = useRouter()
const recordsPanelRef = ref(null)
const { currentExamWorkspaceCard, currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)
const currentExamTitle = computed(() => currentExamWorkspaceCard.value?.title || '真题模考')
const currentExamSubtitle = computed(() => currentExamWorkspaceCard.value?.subtitle || '按年份开始模考')
const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
const showSpecialPracticeEntry = computed(() => isSpecialPracticeExamEnabled(selectedExamCode.value))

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
  recordsPanelRef.value?.$el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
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

async function openSpecialPractice() {
  if (!showSpecialPracticeEntry.value) return
  await router.push(
    buildPracticeLocation({
      examCode: selectedExamCode.value
    })
  )
}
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
        <ExamCountdownCard
          v-if="selectedExamCode"
          class="campaign-countdown"
          :exam-code="selectedExamCode"
          :exam-title="currentExamTitle"
        />

        <MockExamOverviewPanel :global-overview-panel="globalOverviewPanel" />

        <section v-if="showSpecialPracticeEntry" class="special-practice-entry" aria-label="专项训练入口">
          <div class="special-practice-copy">
            <span class="special-practice-eyebrow">专项训练</span>
            <span class="special-practice-text">按章节 / 考点 / 关键词刷题，可作为模考之外的日常训练</span>
          </div>
          <button type="button" class="special-practice-action" @click="openSpecialPractice">
            进入练题矩阵
            <span aria-hidden="true">→</span>
          </button>
        </section>

        <div class="campaign-main">
          <aside class="campaign-sidebar">
            <MockExamYearSidebar
              :year-cards="yearCards"
              :selected-year="selectedYear"
              @update-selected-year="updateSelectedYear"
            />
          </aside>
          
          <div class="campaign-content">
            <MockExamDashboardPanel
              :current-exam-title="currentExamTitle"
              :current-exam-subtitle="currentExamSubtitle"
              :current-exam-workspace-card="currentExamWorkspaceCard"
              :hero-meta="heroMeta"
              :dashboard-stats="dashboardStats"
              :hero-tag-list="heroTagList"
              :hero-banner-visible="heroBannerVisible"
              :hero-banner-action-mode="heroBannerActionMode"
              :hero-banner-state-label="heroBannerStateLabel"
              :hero-banner-text="heroBannerText"
              :creating="creating"
              :selected-year-card="selectedYearCard"
              :hero-banner-action-label="heroBannerActionLabel"
              :action-error-text="actionErrorText"
              :stats-loading="statsLoading"
              :analytics-ready="analyticsReady"
              :stats-error-text="statsErrorText"
              :hero-footer-stats="heroFooterStats"
              :route-query-exam="String(route.query?.exam || '')"
              @show-history="showHistoryPanel"
              @hero-action="handleHeroBannerAction"
            />

            <MockExamRecordsPanel
              ref="recordsPanelRef"
              :history-error-text="historyErrorText"
              :history-hydrated-once="historyHydratedOnce"
              :selected-year-history-rows="selectedYearHistoryRows"
              :selected-year="selectedYear"
              :format-score="formatScore"
              :format-minutes-compact="formatMinutesCompact"
              @open-result="openHistoryResult"
              @open-review="openHistoryReview"
            />
          </div>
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
  color: var(--text-main, #0f172a);
  background: var(--bg-primary, #ffffff);
  background-image: radial-gradient(circle at top right, rgba(96, 165, 250, 0.08), transparent 45%),
                    radial-gradient(circle at bottom left, rgba(59, 130, 246, 0.05), transparent 40%);
  min-height: 100vh;
}

.campaign-shell {
  display: grid;
  gap: 24px;
}

.special-practice-entry {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 16px;
  border-radius: 12px;
  background: rgba(248, 250, 252, 0.74);
  border: 1px dashed rgba(148, 163, 184, 0.45);
}

.special-practice-copy {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  flex-wrap: wrap;
}

.special-practice-eyebrow {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.18);
  color: #475569;
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.special-practice-text {
  color: var(--text-muted, #64748b);
  font-size: 0.82rem;
  line-height: 1.5;
}

.special-practice-action {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 14px;
  border-radius: 999px;
  background: transparent;
  color: #475569;
  font-size: 0.78rem;
  font-weight: 700;
  border: 1px solid rgba(148, 163, 184, 0.5);
  cursor: pointer;
  transition: all 0.18s ease;
}

.special-practice-action:hover {
  background: rgba(255, 255, 255, 0.96);
  color: var(--learn-primary-strong, #2563eb);
  border-color: var(--learn-primary-strong, #2563eb);
}

.campaign-main {
  display: grid;
  gap: 24px;
  grid-template-columns: 240px 1fr;
  align-items: start;
}

.campaign-sidebar {
  position: sticky;
  top: 24px;
}

.campaign-content {
  display: grid;
  gap: 24px;
  min-width: 0;
}

.login-hero {
  padding: 40px;
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(280px, auto);
  gap: 32px;
  align-items: center;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9) 0%, rgba(248, 250, 252, 0.8) 100%);
  border-radius: 20px;
  border: 1px solid var(--glass-border, rgba(255,255,255,0.6));
  box-shadow: var(--shadow-glass, 0 10px 30px rgba(15,23,42,0.05));
}

.login-hero-copy {
  display: grid;
  gap: 12px;
}

.login-hero-copy h2 {
  margin: 0;
  font-size: 2.6rem;
  line-height: 1.1;
  font-weight: 900;
  color: var(--text-main, #0f172a);
}

.login-hero-copy p {
  margin: 0;
  color: var(--text-muted, #64748b);
  line-height: 1.6;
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

.login-feature-list {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.login-feature-list span {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
  padding: 0 14px;
  border-radius: 999px;
  background: #ffffff;
  color: var(--text-muted, #64748b);
  font-size: 0.8rem;
  font-weight: 700;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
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
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.btn:hover {
  transform: translateY(-2px);
}

.btn.primary {
  background: linear-gradient(135deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  color: #ffffff;
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.25);
}

.btn.primary:hover {
  box-shadow: 0 12px 28px rgba(59, 130, 246, 0.35);
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 800;
  width: fit-content;
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent-strong, #3b82f6);
}

@media (max-width: 920px) {
  .mock-exam-view {
    gap: 28px;
    padding-top: 40px;
  }

  .special-practice-entry {
    flex-direction: column;
    align-items: flex-start;
  }

  .campaign-main {
    grid-template-columns: 1fr;
  }

  .campaign-sidebar {
    position: static;
  }

  .login-hero {
    grid-template-columns: 1fr;
    display: grid;
  }

  .login-hero-side > .btn {
    width: 100%;
  }
}

@media (max-width: 720px) {
  .mock-exam-view {
    padding-inline: 20px;
  }

  .login-hero {
    padding: 24px;
  }

  .special-practice-entry {
    padding: 20px;
  }

  .special-practice-action {
    width: 100%;
    justify-content: center;
  }
}

@media (max-width: 560px) {
  .login-hero-copy h2 {
    font-size: 2.2rem;
  }
}
</style>
