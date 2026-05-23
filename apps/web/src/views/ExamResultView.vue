<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import LearningBackButton from '../components/LearningBackButton.vue'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'
import { useExamResultPage } from '../composables/pages/useExamResultPage'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  }
})

const route = useRoute()
const { currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)
const sessionIdRef = computed(() => props.sessionId)
const {
  loading,
  errorText,
  result,
  heroState,
  heroMeta,
  pageHeroMode,
  hasAnyAnswer,
  objectiveRatio,
  subjectiveOverviewText,
  durationSummaryText,
  subjectCards,
  objectiveResultCells,
  shouldShowSecondaryReviewEntry,
  objectiveLegendItems,
  subjectiveHeatmapCards,
  retryOcrErrorText,
  retrySubjectiveOcr,
  isRetryingSubjectiveOcr,
  startReview,
  goBackToMockExam,
  loadResult
} = useExamResultPage(sessionIdRef)

const subjectGridColumnCount = computed(() => {
  const count = Array.isArray(subjectCards.value) ? subjectCards.value.length : 0
  return String(Math.max(count, 1))
})
</script>

<template>
  <section class="exam-result-view" :style="currentExamAccentStyle">
    <div v-if="loading && !result?.session" class="result-state loading">结果加载中...</div>
    <div v-else-if="errorText && !result?.session" class="result-state error">
      <strong>结果加载失败</strong>
      <p>{{ errorText }}</p>
      </div>

    <template v-else-if="result?.session">
      <header class="result-head">
        <nav class="result-head-nav">
          <LearningBackButton class="page-back-btn" label="返回模考中心" @click="goBackToMockExam" />
        </nav>
        <div class="result-head-content">
          <h2>模考结果</h2>
          <p v-if="durationSummaryText" class="result-duration-summary">{{ durationSummaryText }}</p>
        </div>
      </header>

      <section class="result-top-stage">
        <section v-if="pageHeroMode === 'processing'" class="hero-score-card processing-hero-card">
          <div class="hero-score-main mode-processing">
            <small>状态</small>
            <h3 class="hero-major-title">{{ heroState?.title || '主观题正在批改中' }}</h3>
            <strong class="hero-status-value">{{ heroState?.status || '批改中' }}</strong>
            <p class="hero-description">{{ heroState?.description || '即时判分题已出分，主观题结果更新中。' }}</p>
            <div class="hero-meta-row">
              <span class="hero-meta-chip">
                <small>即时判分题得分</small>
                <strong>{{ `${result.session.objectiveScore}/${result.session.objectiveTotalScore}` }}</strong>
              </span>
              <span class="hero-meta-chip">
                <small>考试总用时</small>
                <strong>{{ `${Number(result.session.usedMinutes || 0)} 分钟` }}</strong>
              </span>
            </div>
          </div>
          <div class="hero-side-stack">
            <div class="hero-action-row heatmap-actions">
              <button type="button" class="hero-action-btn hero-action-btn-primary" @click="startReview('all')">
                查看全卷解析
              </button>
              <button
                v-if="shouldShowSecondaryReviewEntry"
                type="button"
                class="hero-action-btn hero-action-btn-secondary"
                @click="startReview('wrong_only')"
              >
                仅查看错题解析
              </button>
            </div>
          </div>
        </section>

        <section v-else class="hero-score-card result-hero-body">
          <div class="hero-score-main" :class="`mode-${pageHeroMode}`">
            <div class="hero-score-header">
              <span class="hero-status-badge">{{ heroState?.mode === 'graded' ? '已出分' : (heroState?.title || '状态') }}</span>
            </div>
            <div v-if="heroState?.mode === 'graded'" class="hero-score-stack">
              <div class="hero-score-giant">
                <strong class="hero-score-value">{{ heroState?.score }}</strong>
                <div class="hero-score-context">
                  <small>满分 {{ heroState?.total }}</small>
                  <span>得分率 {{ heroState?.total ? Math.round((Number(heroState?.score) / Number(heroState?.total)) * 100) : 0 }}%</span>
                </div>
              </div>
            </div>
            <div v-else class="hero-status-stack">
              <strong class="hero-status-value">{{ heroState?.status }}</strong>
            </div>
            <p class="hero-description">{{ heroState?.description }}</p>

            <div class="hero-meta-row">
              <span v-for="item in heroMeta" :key="item.key" class="hero-meta-chip">
                <small>{{ item.label }}</small>
                <strong>{{ item.value }}</strong>
              </span>
            </div>

            <div class="hero-action-row heatmap-actions">
              <button type="button" class="hero-action-btn hero-action-btn-primary" @click="startReview('all')">
                查看全卷解析
              </button>
              <button
                v-if="shouldShowSecondaryReviewEntry"
                type="button"
                class="hero-action-btn hero-action-btn-secondary"
                @click="startReview('wrong_only')"
              >
                仅查看错题解析
              </button>
            </div>
          </div>

          <div class="hero-side-stack">
            <div v-if="pageHeroMode === 'graded'" class="hero-ring-card">
              <div
                class="score-ring mini-ring"
                :style="{ background: `conic-gradient(var(--card-accent) 0 ${ringDisplay?.objectivePercent ?? 50}%, var(--card-illustration-alt, #93c5fd) ${ringDisplay?.objectivePercent ?? 50}% 100%)` }"
              >
                <div class="score-ring-inner">
                  <small>客观占比</small>
                  <strong>{{ ringDisplay?.objectivePercent ?? 50 }}%</strong>
                </div>
              </div>
              <div class="score-ring-legend">
                <span class="legend-line objective">{{ ringDisplay?.objectiveLabel || '客观题' }}</span>
                <span class="legend-line subjective">{{ ringDisplay?.subjectiveLabel || '主观题' }}</span>
              </div>
            </div>
            <div v-if="hasAnyAnswer && subjectCards.length" class="hero-subject-panel">
              <h4 class="hero-subject-title">分科表现</h4>
              <ul class="subject-list">
                <li v-for="subject in subjectCards" :key="subject.subject" class="subject-row">
                  <strong class="subject-row-name">{{ subject.label || subject.subject }}</strong>
                  <span class="subject-row-meta">{{ subject.correct }}/{{ subject.total }}</span>
                  <span class="subject-row-bar" aria-hidden="true">
                    <span :style="{ width: `${subject.progress}%` }"></span>
                  </span>
                  <span class="subject-row-percent">{{ subject.progress }}%</span>
                </li>
              </ul>
            </div>
          </div>
        </section>
      </section>

      <section v-if="!hasAnyAnswer" class="result-empty-tip" aria-live="polite">
        <span class="result-empty-text">本次模考未作答任何题目。可重新开考或查看完整试卷解析。</span>
      </section>

      <section v-if="hasAnyAnswer" class="result-section objective-detail-section">
        <div class="section-head detail-head">
          <h3 class="section-title">
            客观题
            <span class="section-title-meta">{{ `${result.session.objectiveScore}/${result.session.objectiveTotalScore}` }} · 正确率 {{ `${result.summary.objectiveAccuracy}%` }}</span>
          </h3>
        </div>
        <div class="heatmap-shell objective-shell">
          <div class="heatmap-block-head">
            <div>
              <h4>即时判分题分布</h4>
            </div>
            <div class="heatmap-legend">
              <span v-for="item in objectiveLegendItems" :key="item.tone" class="legend-chip" :class="item.tone">{{ item.label }}</span>
            </div>
          </div>
          <div v-if="objectiveResultCells.length" class="heatmap-grid">
            <button
              v-for="item in objectiveResultCells"
              :key="item.questionUid"
              type="button"
              class="heatmap-cell"
              :class="item.tone"
              :title="`${item.year} 年第 ${item.questionId} 题 · ${item.description}`"
              :aria-label="`查看 ${item.year} 年第 ${item.questionId} 题全卷解析`"
              @click="startReview('all', item.questionUid)"
            >
              <span>{{ item.questionId }}</span>
            </button>
          </div>
          <div v-else class="empty-tip result-list-empty">暂无即时判分题结果。</div>
        </div>
      </section>

      <section v-if="hasAnyAnswer" class="result-section subjective-archive-section">
        <div class="section-head detail-head">
          <h3 class="section-title">
            主观题
            <span class="section-title-meta">{{ `${result.session.subjectiveAwardedScore}/${result.session.subjectiveTotalScore}` }} · {{ subjectiveOverviewText }}</span>
          </h3>
        </div>
        <p v-if="retryOcrErrorText" class="error-text">{{ retryOcrErrorText }}</p>
        <div class="subjective-band">
          <div v-if="subjectiveHeatmapCards.length" class="subjective-archive-grid">
              <article
                v-for="item in subjectiveHeatmapCards"
                :key="item.questionUid"
                role="button"
                tabindex="0"
                class="subjective-card subjective-archive-card"
                :class="item.tone"
                :title="`${item.year} 年第 ${item.questionId} 题 · ${item.summary}`"
                :aria-label="`查看 ${item.year} 年第 ${item.questionId} 题全卷解析`"
                @click="startReview('all', item.questionUid)"
                @keydown.enter.prevent="startReview('all', item.questionUid)"
                @keydown.space.prevent="startReview('all', item.questionUid)"
              >
                <div class="subjective-card-top archive-card-top">
                  <div class="archive-question-label">
                    <span class="archive-question-pill">{{ item.questionId }}</span>
                  </div>
                  <span class="archive-subject-badge">{{ item.subjectBadge }}</span>
                </div>
                <div class="archive-score-wrap" :class="{ failed: item.variant === 'failed' }">
                  <strong>{{ item.statusText }}</strong>
                </div>
                <div class="archive-footer">
                  <span class="archive-tag" :class="`tone-${item.diagnosisTone}`">{{ item.diagnosisTag }}</span>
                  <p v-if="item.archiveSummary !== item.diagnosisTag" class="archive-summary">{{ item.archiveSummary }}</p>
                </div>
                <button
                  v-if="item.canRetryOcr"
                  type="button"
                  class="retry-ocr-btn"
                  :disabled="isRetryingSubjectiveOcr(item.questionUid)"
                  @click.stop="retrySubjectiveOcr(item)"
                >
                  {{ isRetryingSubjectiveOcr(item.questionUid) ? '识别中...' : '重新识别' }}
                </button>
              </article>
          </div>
          <div v-else class="empty-tip result-list-empty">暂无主观题结果。</div>
        </div>
      </section>

    </template>
  </section>
</template>

<style scoped>
.exam-result-view {
  --result-surface: var(--bg-primary);
  --result-card: var(--glass-panel);
  --result-border: var(--glass-border);
  --result-shadow: var(--shadow-glass);
  --result-shadow-soft: 0 10px 28px rgba(15, 23, 42, 0.05);
  width: min(1108px, calc(100% - 40px));
  margin: 0 auto;
  padding: 3rem 0 5rem;
  display: grid;
  gap: 2rem;
  color: var(--text-main);
  background: var(--result-surface);
  background-image: radial-gradient(circle at top right, rgba(96, 165, 250, 0.08), transparent 45%),
                    radial-gradient(circle at bottom left, rgba(59, 130, 246, 0.05), transparent 40%);
  min-height: 100vh;
}

.result-state {
  border-radius: 16px;
  padding: 2rem;
  background: var(--result-card);
  border: 1px solid var(--result-border);
  box-shadow: var(--result-shadow-soft);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
}

.result-state strong {
  font-size: 1.1rem;
  font-weight: 800;
}

.result-state p,
.result-state .state-hint {
  margin: 0.6rem 0 0;
  color: var(--text-muted);
}

.result-top-stage {
  background: var(--result-card);
  border: 1px solid var(--result-border);
  border-radius: 8px;
  box-shadow: var(--result-shadow-soft);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  transition: var(--transition-base);
}

.result-top-stage {
  padding: 1.5rem;
}

.track-card,
.result-panel,
.heatmap-shell,
.subjective-band {
  background: var(--result-card);
  border: 1px solid var(--result-border);
  border-radius: 20px;
  box-shadow: var(--result-shadow);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  transition: var(--transition-base);
}

.result-head {
  display: grid;
  gap: 0.9rem;
  max-width: 58rem;
  margin-bottom: 1.25rem;
  animation: fadeInDown 0.6s ease-out;
}

@keyframes fadeInDown {
  0% { opacity: 0; transform: translateY(-20px); }
  100% { opacity: 1; transform: translateY(0); }
}

.result-head-nav {
  display: flex;
}

.result-head-content {
  display: grid;
  gap: 0.45rem;
}

.result-head h2 {
  margin: 0;
  font-size: clamp(2.2rem, 4vw, 3.2rem);
  line-height: 1.1;
  font-weight: 800;
  color: var(--text-main);
  letter-spacing: -0.02em;
}

.result-head p,
.result-duration-summary {
  margin: 0;
  max-width: 50rem;
  color: var(--text-muted);
  font-size: 0.95rem;
  line-height: 1.5;
  font-weight: 600;
}

.page-back-btn,
.section-badge,
.hero-meta-chip,
.archive-tag,
.legend-chip,
.heatmap-tag,
.legend-line {
  border-radius: 8px;
}

.section-badge,
.hero-meta-chip,
.archive-tag,
.legend-chip,
.heatmap-tag,
.legend-line {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  min-height: 2.2rem;
  padding: 0.5rem 1rem;
  background: rgba(255, 255, 255, 0.8);
  border: 1px solid var(--glass-border);
  color: var(--text-muted);
  font-size: 0.85rem;
  font-weight: 700;
  box-shadow: 0 4px 10px rgba(0,0,0,0.02);
}

.section-badge {
  width: fit-content;
  min-height: 2.2rem;
  padding: 0.45rem 1rem;
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent-strong);
  font-size: 0.82rem;
  font-weight: 800;
}

.section-badge {
  border-radius: 8px;
}

.hero-score-card {
  display: grid;
  gap: 1.25rem;
  padding: 0;
  border-radius: 0;
  background: transparent;
  border: 0;
  box-shadow: none;
}

.result-hero-body {
  grid-template-columns: minmax(0, 1fr) minmax(280px, 360px);
  align-items: start;
}

.processing-hero-card {
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
}

@media (max-width: 960px) {
  .result-hero-body {
    grid-template-columns: minmax(0, 1fr);
  }
}

.hero-score-main,
.hero-score-stack,
.hero-status-stack,
.hero-side-stack {
  display: grid;
  gap: 0.85rem;
}

.hero-major-title {
  margin: 0;
  font-size: clamp(2rem, 3.4vw, 2.8rem);
  line-height: 1.1;
  font-weight: 800;
  color: var(--text-main);
  letter-spacing: -0.02em;
}

.hero-description,
.subject-card p,
.archive-summary,
.archive-feedback,
.archive-hint,
.section-head span,
.heatmap-block-head span,
.result-list-empty,
.result-state.loading,
.result-state.error,
.error-text {
  color: var(--text-muted);
}

.hero-description {
  font-size: 0.95rem;
  line-height: 1.6;
}

.hero-meta-row,
.hero-action-row,
.archive-meta-row,
.heatmap-legend,
.heatmap-actions,
.detail-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.hero-action-row {
  margin-top: 0.5rem;
}

.hero-action-btn {
  min-height: 3rem;
  padding: 0.8rem 1.4rem;
  border-radius: 8px;
  border: 1px solid var(--glass-border);
  background: var(--glass-panel);
  color: var(--text-main);
  font-size: 0.96rem;
  font-weight: 800;
  cursor: pointer;
  box-shadow: 0 4px 10px rgba(0,0,0,0.02);
  transition: var(--transition-base);
}

.hero-action-btn-primary {
  border: none;
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-accent-strong) 100%);
  color: #ffffff;
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.3);
}

.hero-action-btn-secondary {
  background: rgba(241, 245, 249, 0.8);
}

.hero-action-btn:hover {
  transform: translateY(-2px);
}

.hero-action-btn-primary:hover {
  background: linear-gradient(135deg, var(--card-illustration-end) 0%, var(--card-accent) 100%);
  box-shadow: 0 12px 28px rgba(59, 130, 246, 0.4);
}

.hero-action-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
  transform: none;
}

.hero-score-main {
  align-content: start;
  justify-items: start;
}

.result-hero-body {
  grid-template-columns: minmax(0, 1fr) minmax(280px, 0.72fr);
  align-items: center;
}

.hero-score-main small,
.archive-question-meta,
.subjective-band-head span,
.heatmap-block-head h4 {
  font-size: 0.88rem;
  font-weight: 800;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.detail-summary-pair strong {
  font-size: clamp(1.4rem, 2.4vw, 2rem);
  line-height: 1;
  font-weight: 900;
  letter-spacing: -0.02em;
  color: var(--text-main);
}

.hero-score-value {
  font-size: clamp(2.9rem, 5vw, 4.4rem);
  line-height: 1;
  font-weight: 900;
  letter-spacing: -0.03em;
  color: var(--text-main);
}

.hero-score-value span {
  font-size: 0.4em;
  color: var(--text-muted);
}

.hero-status-value {
  font-size: clamp(1.9rem, 4vw, 2.8rem);
  line-height: 1.1;
  font-weight: 800;
  color: var(--text-main);
}

.hero-meta-chip {
  min-height: 0;
  padding: 0;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.4rem;
  background: transparent;
  border: 0;
  box-shadow: none;
  border-radius: 0;
}

.hero-meta-chip small {
  color: var(--text-muted);
  font-size: 0.8rem;
  font-weight: 700;
}

.hero-meta-chip strong {
  color: var(--text-main);
  font-size: 1.1rem;
  font-weight: 800;
}

/* Score Ring Styles */
.score-ring.mini-ring {
  position: relative;
  width: 180px;
  height: 180px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  box-shadow: 0 8px 32px rgba(15, 23, 42, 0.08);
  margin: 0 auto;
  animation: scaleIn 0.8s cubic-bezier(0.34, 1.56, 0.64, 1);
}

@keyframes scaleIn {
  from { transform: scale(0.8); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}

.score-ring.mini-ring .score-ring-inner {
  display: grid;
  place-items: center;
  align-content: center;
  gap: 0.2rem;
  width: 140px;
  height: 140px;
  border-radius: 50%;
  background: var(--result-surface);
  box-shadow: inset 0 2px 8px rgba(15, 23, 42, 0.04);
}

.score-ring.mini-ring small {
  margin-top: 0.4rem;
  color: var(--text-muted);
  font-size: 0.75rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.score-ring.mini-ring strong {
  color: var(--text-main);
  font-size: 1.8rem;
  font-weight: 900;
  line-height: 1;
}

.hero-ring-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1.5rem;
}

.score-ring-legend {
  display: flex;
  gap: 1.25rem;
}

.legend-line {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.8rem;
  font-weight: 700;
  color: var(--text-muted);
}

.legend-line::before {
  content: '';
  display: block;
  width: 10px;
  height: 10px;
  border-radius: 3px;
}

.legend-line.objective::before { background: var(--card-accent, #3b82f6); }
.legend-line.subjective::before { background: var(--card-illustration-alt, #93c5fd); }

.hero-status-badge {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent-strong);
  font-size: 0.8rem;
  font-weight: 800;
  margin-bottom: 0.5rem;
}

.hero-score-giant {
  display: flex;
  align-items: flex-end;
  gap: 1.25rem;
}

.hero-score-context {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  padding-bottom: 0.6rem;
}

.hero-score-context small {
  color: var(--text-muted);
  font-size: 0.85rem;
  font-weight: 800;
  text-transform: uppercase;
}

.hero-score-context span {
  color: var(--card-accent-strong);
  font-size: 0.95rem;
  font-weight: 800;
}

.result-panel {
  padding: 2rem 2.25rem;
}

.section-head {
  margin-bottom: 1.25rem;
}

.section-title-group {
  display: grid;
  gap: 0.5rem;
}

.section-title-group h3,
.section-title {
  margin: 0;
  font-size: 1.45rem;
  line-height: 1.2;
  font-weight: 800;
  color: var(--text-main);
  letter-spacing: 0;
  text-transform: none;
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.75rem;
}

.section-title-meta {
  font-size: 0.92rem;
  font-weight: 600;
  color: var(--text-muted);
  letter-spacing: 0;
}

.section-description {
  margin: 0;
  color: var(--text-muted);
  font-size: 0.95rem;
  line-height: 1.6;
}

.legend-chip.correct {
  background: #dcfce7;
  border-color: #bbf7d0;
  color: #166534;
}

.legend-chip.wrong {
  background: #fee2e2;
  border-color: #fecaca;
  color: #991b1b;
}

.legend-chip.unanswered {
  background: #f1f5f9;
  border-color: #e2e8f0;
  color: #64748b;
}

.detail-head {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 28rem);
  gap: 1rem 1.5rem;
  align-items: end;
}

.detail-summary {
  justify-self: end;
  align-items: end;
  justify-content: flex-end;
  max-width: 100%;
}

.objective-detail-summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, max-content));
  gap: 0.6rem 1.25rem;
  justify-items: end;
}

.objective-detail-summary .detail-summary-progress {
  grid-column: 1 / -1;
}

.subjective-detail-summary {
  display: grid;
  gap: 0.75rem;
  justify-items: end;
}

.detail-summary-pair {
  display: grid;
  gap: 0.35rem;
}

.detail-summary-pair small {
  color: var(--text-muted);
  font-size: 0.82rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.detail-summary-progress {
  width: min(100%, 18rem);
  height: 10px;
  border-radius: 999px;
  background: rgba(226, 232, 240, 0.8);
  overflow: hidden;
}

.detail-summary-progress span {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
  border-radius: 999px;
  transition: width 1s cubic-bezier(0.4, 0, 0.2, 1);
}

.detail-summary-note {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  margin: 0;
  color: var(--text-muted);
  line-height: 1.6;
  justify-content: flex-end;
  text-align: right;
}

.track-overview-dot {
  width: 0.6rem;
  height: 0.6rem;
  margin-top: 0.45rem;
  flex: 0 0 auto;
  border-radius: 50%;
  background: var(--card-accent);
}

.result-empty-tip {
  padding: 1rem 1.25rem;
  border-radius: 12px;
  background: rgba(248, 250, 252, 0.74);
  border: 1px dashed rgba(148, 163, 184, 0.45);
  color: var(--text-muted);
  font-size: 0.92rem;
  line-height: 1.6;
  text-align: center;
}

.hero-subject-panel {
  padding: 1rem 1.1rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid rgba(226, 232, 240, 0.72);
  display: grid;
  gap: 0.6rem;
}

.hero-subject-title {
  margin: 0;
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--text-muted);
  letter-spacing: 0.02em;
}

.subject-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 0.4rem;
}

.subject-row {
  display: grid;
  grid-template-columns: minmax(64px, auto) minmax(48px, auto) 1fr 44px;
  align-items: center;
  gap: 0.6rem;
  padding: 0.25rem 0;
}

.subject-row-name {
  font-weight: 700;
  font-size: 0.9rem;
  color: var(--text-main);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.subject-row-meta {
  font-size: 0.8rem;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.subject-row-bar {
  display: block;
  height: 4px;
  background: rgba(226, 232, 240, 0.85);
  border-radius: 999px;
  overflow: hidden;
}

.subject-row-bar > span {
  display: block;
  height: 100%;
  background: var(--card-accent);
}

.subject-row-percent {
  text-align: right;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--card-accent);
}

@media (max-width: 720px) {
  .subject-row {
    grid-template-columns: 1fr auto;
    grid-template-areas:
      'name percent'
      'meta meta'
      'bar bar';
    gap: 0.4rem 0.8rem;
  }

  .subject-row-name { grid-area: name; }
  .subject-row-meta { grid-area: meta; }
  .subject-row-bar  { grid-area: bar; }
  .subject-row-percent { grid-area: percent; }
}

.heatmap-shell,
.subjective-band {
  padding: 2rem;
}

.heatmap-block-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  margin-bottom: 2rem;
  flex-wrap: wrap;
  gap: 1rem;
}

.heatmap-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(48px, 1fr));
  gap: 12px;
}

.heatmap-cell {
  aspect-ratio: 1;
  display: grid;
  place-items: center;
  border-radius: 8px;
  border: none;
  font-size: 1rem;
  font-weight: 800;
  cursor: pointer;
  transition: var(--transition-base);
}

.heatmap-cell:hover {
  transform: scale(1.1);
  box-shadow: 0 8px 16px rgba(0,0,0,0.1);
}

.heatmap-cell.correct {
  background: #dcfce7;
  color: #166534;
}

.heatmap-cell.wrong {
  background: #fee2e2;
  color: #991b1b;
}

.heatmap-cell.unanswered {
  background: #f1f5f9;
  color: #64748b;
}

.subjective-archive-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 1.5rem;
}

.subjective-archive-card {
  padding: 1.5rem;
  border-radius: 8px;
  border: 1px solid var(--glass-border);
  background: rgba(255, 255, 255, 0.72);
  display: grid;
  gap: 1.2rem;
  cursor: pointer;
  transition: var(--transition-base);
}

.subjective-archive-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.07);
}

.archive-card-top {
  display: flex;
  justify-content: space-between;
}

.archive-question-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: var(--card-accent);
  color: white;
  font-weight: 900;
  font-size: 1.1rem;
}

.archive-score-wrap strong {
  font-size: 2rem;
  font-weight: 900;
}

.archive-footer {
  display: flex;
  gap: 1rem;
  align-items: center;
}

@media (max-width: 900px) {
  .result-hero-body,
  .processing-hero-card {
    grid-template-columns: 1fr;
  }

  .detail-head {
    grid-template-columns: 1fr;
    align-items: start;
  }

  .detail-summary,
  .subjective-detail-summary {
    justify-self: start;
    justify-content: flex-start;
    justify-items: start;
    text-align: left;
  }

  .detail-summary-note {
    justify-content: flex-start;
    text-align: left;
  }
}

@media (max-width: 600px) {
  .exam-result-view {
    width: min(100%, calc(100% - 24px));
    padding: 2rem 0 4rem;
  }

  .result-panel,
  .heatmap-shell,
  .subjective-band,
  .result-top-stage {
    padding: 1.25rem;
  }

  .subject-grid {
    grid-template-columns: 1fr;
  }
}
</style>


