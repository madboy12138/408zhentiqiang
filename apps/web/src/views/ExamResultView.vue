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
const { currentExamWorkspaceCard, currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)
const sessionIdRef = computed(() => props.sessionId)
const {
  loading,
  errorText,
  result,
  heroState,
  heroMeta,
  pageHeroMode,
  ringDisplay,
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
          <div class="result-head-tags">
            <span v-if="currentExamWorkspaceCard?.title" class="result-workspace-pill">{{ currentExamWorkspaceCard.title }}</span>
            <span v-if="result?.session?.year" class="result-session-chip">{{ `${result.session.year} 年真题模考` }}</span>
          </div>
          <h2>模考结果</h2>
          <p v-if="durationSummaryText" class="result-duration-summary">{{ durationSummaryText }}</p>
        </div>
      </header>

      <section class="result-top-stage">
        <section v-if="pageHeroMode === 'processing'" class="hero-score-card processing-hero-card">
          <div class="processing-hero-main">
            <div class="processing-status-pill">
              <span class="processing-status-dot" aria-hidden="true"></span>
              <span>批改中</span>
            </div>
            <div class="processing-copy-stack">
              <h3 class="processing-hero-title">主观题正在批改中</h3>
              <p class="processing-hero-highlight">即时判分题已出分</p>
              <p class="processing-hero-description">主观题结果更新中。</p>
            </div>
            <div class="processing-chip-row">
              <span class="processing-chip">
                <small>即时判分题得分</small>
                <strong>{{ `${result.session.objectiveScore}/${result.session.objectiveTotalScore}` }}</strong>
              </span>
              <span class="processing-chip">
                <small>考试总用时</small>
                <strong>{{ `${Number(result.session.usedMinutes || 0)} 分钟` }}</strong>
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
          <div class="processing-hero-visual" aria-hidden="true">
            <div class="processing-visual-wrap">
              <div class="processing-orbit">
                <span class="processing-orbit-halo halo-one"></span>
                <span class="processing-orbit-halo halo-two"></span>
                <div class="processing-orbit-ring">
                  <span class="processing-orbit-gloss"></span>
                  <div class="processing-core">
                    <span class="processing-core-ping ping-one"></span>
                    <span class="processing-core-ping ping-two"></span>
                    <span class="processing-core-dot"></span>
                  </div>
                </div>
              </div>
              <div class="processing-energy-stack">
                <span class="processing-energy-line line-one"></span>
                <span class="processing-energy-line line-two"></span>
                <span class="processing-energy-line line-three"></span>
                <span class="processing-energy-line line-four"></span>
              </div>
            </div>
          </div>
        </section>

        <section v-else class="hero-score-card result-hero-body">
          <div class="hero-score-main" :class="`mode-${pageHeroMode}`">
            <span class="hero-eyebrow">{{ heroState?.eyebrow }}</span>
            <p v-if="heroState?.kicker" class="hero-kicker">{{ heroState?.kicker }}</p>
            <div v-if="heroState?.mode === 'graded'" class="hero-score-stack">
              <small>{{ heroState?.status }}</small>
              <h3 class="hero-major-title">{{ heroState?.title }}</h3>
              <strong class="hero-score-value">
                {{ heroState?.score }}
                <span>/ {{ heroState?.total }}</span>
              </strong>
            </div>
            <div v-else class="hero-status-stack">
              <small>{{ heroState?.status }}</small>
              <h3 class="hero-major-title">{{ heroState?.title }}</h3>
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

          <div class="hero-ring-card">
            <div v-if="pageHeroMode === 'graded'"
              class="score-ring"
              :style="{ background: `conic-gradient(var(--card-accent) 0 ${ringDisplay?.objectivePercent ?? 50}%, var(--card-illustration-alt) ${ringDisplay?.objectivePercent ?? 50}% 100%)` }"
            >
              <div class="score-ring-inner">
                <small>得分构成</small>
                <strong>{{ `${ringDisplay?.objectivePercent}%` }}</strong>
              </div>
            </div>
            <div v-else class="failed-badge-shell" aria-hidden="true">
              <div class="failed-badge-core">!</div>
            </div>
            <div v-if="pageHeroMode === 'graded'" class="score-ring-legend">
              <span class="legend-line objective">{{ ringDisplay?.objectiveLabel }}</span>
              <span class="legend-line subjective">{{ ringDisplay?.subjectiveLabel }}</span>
            </div>
            <div v-else class="score-ring-legend muted">
              </div>
          </div>
        </section>
      </section>

      <section class="result-summary-grid dual-track-grid">
        <article class="track-card summary-card objective-track-card">
          <div class="track-card-head">
            <small>即时判分题</small>
            <span class="track-rate-pill">{{ `${result.summary.objectiveAccuracy}%` }} 正确率</span>
          </div>
          <div class="track-score-row">
            <strong>{{ `${result.session.objectiveScore}/${result.session.objectiveTotalScore}` }}</strong>
          </div>
          <div class="track-progress" aria-hidden="true">
            <span :style="{ width: `${objectiveRatio}%` }"></span>
          </div>
        </article>

        <article class="track-card summary-card subjective-track-card">
          <div class="track-card-head">
            <small>主观题</small>
            <span class="track-status-pill">状态</span>
          </div>
          <div class="track-score-row">
            <strong>{{ `${result.session.subjectiveAwardedScore}/${result.session.subjectiveTotalScore}` }}</strong>
          </div>
          <p class="track-overview-text">
            <span class="track-overview-dot" aria-hidden="true"></span>
            {{ subjectiveOverviewText }}
          </p>
        </article>
      </section>
      <section class="result-panel">
        <div class="section-head">
          <div class="section-title-group">
            <span class="section-badge">分科表现</span>
          </div>
        </div>
        <div class="subject-grid" :style="{ '--subject-columns': subjectGridColumnCount }">
          <article v-for="subject in subjectCards" :key="subject.subject" class="subject-card">
            <div class="subject-card-top">
              <strong>{{ subject.label || subject.subject }}</strong>
              <span>{{ subject.progress }}%</span>
            </div>
            <p>答对 {{ subject.correct }} / 已答 {{ subject.submitted }} / 总题 {{ subject.total }}</p>
            <div class="subject-progress" aria-hidden="true">
              <span :style="{ width: `${subject.progress}%` }"></span>
            </div>
          </article>
        </div>
      </section>

      <section class="result-section objective-detail-section">
        <div class="section-head">
          <div>
            </div>
        </div>
        <div class="heatmap-shell objective-shell">
          <div class="heatmap-block-head">
            <div>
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

      <section class="result-section subjective-archive-section">
        <div class="section-head">
          <div>
            <h3>主观题结果</h3>
          </div>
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
                    <small>第 {{ item.questionId }} 题</small>
                  </div>
                  <span class="archive-subject-badge">{{ item.subjectBadge }}</span>
                </div>
                <div class="archive-score-wrap" :class="{ failed: item.variant === 'failed' }">
                  <strong>{{ item.statusText }}</strong>
                </div>
                <div class="archive-footer">
                  <span class="archive-tag" :class="`tone-${item.diagnosisTone}`">{{ item.diagnosisTag }}</span>
                  <p class="archive-summary">{{ item.archiveSummary }}</p>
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

.result-top-stage,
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

.result-top-stage {
  padding: 2.5rem;
}

.result-head {
  display: grid;
  gap: 2rem;
  max-width: 58rem;
  margin-bottom: 2rem;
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
  gap: 1rem;
}

.result-head-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.result-head h2 {
  margin: 0;
  font-size: clamp(2.8rem, 5vw, 4.2rem);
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
  font-size: 1rem;
  line-height: 1.6;
  font-weight: 600;
}

.page-back-btn,
.result-workspace-pill,
.result-session-chip,
.processing-status-pill,
.processing-chip,
.section-badge,
.track-rate-pill,
.track-status-pill,
.hero-meta-chip,
.hero-eyebrow,
.archive-tag,
.legend-chip,
.heatmap-tag,
.legend-line {
  border-radius: 999px;
}

.result-workspace-pill,
.result-session-chip,
.processing-chip,
.section-badge,
.track-rate-pill,
.track-status-pill,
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

.processing-status-pill,
.hero-eyebrow,
.section-badge {
  width: fit-content;
  min-height: 2.2rem;
  padding: 0.45rem 1rem;
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent-strong);
  font-size: 0.82rem;
  font-weight: 800;
}

.hero-score-card {
  display: grid;
  gap: 2.5rem;
  padding: 0;
  border-radius: 0;
  background: transparent;
  border: 0;
  box-shadow: none;
}

.processing-hero-card {
  grid-template-columns: minmax(0, 1.35fr) minmax(260px, 0.85fr);
  align-items: center;
}

.processing-hero-main,
.processing-copy-stack,
.hero-score-main,
.hero-score-stack,
.hero-status-stack,
.hero-ring-card {
  display: grid;
  gap: 1rem;
}

.processing-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
}

.processing-status-dot {
  width: 0.6rem;
  height: 0.6rem;
  border-radius: 50%;
  background: #ef4444;
  box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.25);
  animation: processingStatusPulse 1.8s ease-in-out infinite;
}

@keyframes processingStatusPulse {
  0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.4); }
  70% { box-shadow: 0 0 0 8px rgba(239, 68, 68, 0); }
  100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
}

.processing-hero-title,
.hero-major-title {
  margin: 0;
  font-size: clamp(2.4rem, 4vw, 3.4rem);
  line-height: 1.1;
  font-weight: 800;
  color: var(--text-main);
  letter-spacing: -0.02em;
}

.processing-hero-highlight,
.hero-kicker,
.hero-description,
.track-card p,
.subject-card p,
.archive-summary,
.archive-feedback,
.archive-hint,
.section-head span,
.heatmap-block-head span,
.result-list-empty,
.track-overview-text,
.result-state.loading,
.result-state.error,
.error-text {
  color: var(--text-muted);
}

.processing-hero-highlight,
.hero-kicker {
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--text-main);
  text-transform: uppercase;
}

.processing-hero-description,
.hero-description {
  font-size: 0.95rem;
  line-height: 1.6;
}

.processing-chip-row,
.hero-meta-row,
.hero-action-row,
.archive-meta-row,
.heatmap-legend,
.heatmap-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
}

.hero-action-row {
  margin-top: 0.5rem;
}

.hero-action-btn {
  min-height: 3rem;
  padding: 0.8rem 1.4rem;
  border-radius: 12px;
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

.processing-chip {
  justify-content: space-between;
  min-width: min(100%, 14rem);
  padding-inline: 1.1rem;
  background: rgba(255, 255, 255, 0.9);
}

.processing-chip small {
  color: var(--text-muted);
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
}

.processing-chip strong {
  color: var(--text-main);
  font-size: 1.1rem;
  font-weight: 800;
}

.processing-hero-visual {
  display: grid;
  place-items: center;
}

.processing-visual-wrap {
  display: grid;
  grid-template-columns: auto auto;
  align-items: center;
  gap: 1.5rem;
}

.processing-orbit {
  position: relative;
  width: 210px;
  height: 210px;
  display: grid;
  place-items: center;
}

.processing-orbit-halo {
  position: absolute;
  inset: 5%;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.2), transparent 72%);
  animation: processingHaloPulse 3s ease-in-out infinite;
}

@keyframes processingHaloPulse {
  0% { transform: scale(0.9); opacity: 0.5; }
  50% { transform: scale(1.1); opacity: 1; }
  100% { transform: scale(0.9); opacity: 0.5; }
}

.processing-orbit-halo.halo-two {
  inset: 0;
  animation-delay: -1.2s;
}

.processing-orbit-ring {
  position: relative;
  width: 156px;
  height: 156px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.95);
  border: 1px solid rgba(59, 130, 246, 0.2);
  box-shadow: 0 16px 36px rgba(59, 130, 246, 0.15);
}

.processing-orbit-gloss {
  position: absolute;
  inset: 12px;
  border-radius: 50%;
  border: 1px dashed rgba(148, 163, 184, 0.3);
  animation: spin 10s linear infinite;
}

@keyframes spin { 100% { transform: rotate(360deg); } }

.processing-core {
  position: relative;
  width: 64px;
  height: 64px;
  display: grid;
  place-items: center;
}

.processing-core-ping {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: rgba(59, 130, 246, 0.25);
  animation: processingCorePulse 2.4s ease-out infinite;
}

@keyframes processingCorePulse {
  0% { transform: scale(0.8); opacity: 1; }
  100% { transform: scale(2.5); opacity: 0; }
}

.processing-core-ping.ping-two {
  animation-delay: -1.2s;
}

.processing-core-dot {
  position: relative;
  z-index: 1;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: linear-gradient(135deg, #60a5fa, #1d4ed8);
  box-shadow: 0 0 0 10px rgba(59, 130, 246, 0.2);
}

.processing-energy-stack {
  display: grid;
  gap: 1rem;
}

.processing-energy-line {
  height: 10px;
  border-radius: 999px;
  background: linear-gradient(90deg, rgba(191, 219, 254, 0.3), rgba(59, 130, 246, 0.8));
  animation: processingLineFloat 2.6s ease-in-out infinite;
}

@keyframes processingLineFloat {
  0%, 100% { transform: translateX(0) scaleX(1); }
  50% { transform: translateX(10px) scaleX(1.1); opacity: 0.8; }
}

.processing-energy-line.line-one { width: 100px; }
.processing-energy-line.line-two { width: 80px; animation-delay: -0.4s; }
.processing-energy-line.line-three { width: 120px; animation-delay: -0.8s; }
.processing-energy-line.line-four { width: 70px; animation-delay: -1.2s; }

.hero-score-main {
  align-content: start;
  justify-items: start;
}

.result-hero-body {
  grid-template-columns: minmax(0, 1.2fr) minmax(240px, 0.8fr);
  align-items: center;
}

.hero-score-main small,
.track-card-head small,
.archive-question-meta,
.subjective-band-head span,
.heatmap-block-head h4,
.section-head h3,
.section-title-group h3 {
  font-size: 0.88rem;
  font-weight: 800;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.hero-score-value,
.track-score-row strong {
  font-size: clamp(3.4rem, 7vw, 5.2rem);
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
  font-size: clamp(2.2rem, 5vw, 3.4rem);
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

.hero-ring-card {
  display: grid;
  place-items: center;
  gap: 2rem;
}

.score-ring {
  position: relative;
  width: 220px;
  height: 220px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  box-shadow: 0 12px 32px rgba(0,0,0,0.06);
  animation: scaleIn 0.8s cubic-bezier(0.34, 1.56, 0.64, 1);
}

@keyframes scaleIn {
  from { transform: scale(0.8); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}

.score-ring-inner {
  display: grid;
  place-items: center;
  gap: 0.5rem;
  width: 170px;
  height: 170px;
  border-radius: 50%;
  background: #ffffff;
  box-shadow: inset 0 4px 12px rgba(0,0,0,0.04);
}

.score-ring-inner small {
  color: var(--text-muted);
  font-size: 0.8rem;
  font-weight: 700;
}

.score-ring-inner strong {
  color: var(--text-main);
  font-size: 2.2rem;
  font-weight: 900;
}

.score-ring-legend {
  display: flex;
  gap: 1.5rem;
}

.legend-line {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.85rem;
  font-weight: 700;
  border: none;
  background: transparent;
}

.legend-line::before {
  content: '';
  width: 12px;
  height: 12px;
  border-radius: 4px;
}

.legend-line.objective::before { background: var(--card-accent); }
.legend-line.subjective::before { background: var(--card-illustration-end); }

.failed-badge-shell {
  width: 120px;
  height: 120px;
  border-radius: 50%;
  background: rgba(239, 68, 68, 0.1);
  display: grid;
  place-items: center;
}

.failed-badge-core {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  background: #ef4444;
  color: white;
  display: grid;
  place-items: center;
  font-size: 2rem;
  font-weight: 900;
}

.result-summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.5rem;
}

.track-card {
  display: grid;
  gap: 1.2rem;
  padding: 2rem;
}

.track-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 16px 36px rgba(15, 23, 42, 0.08);
}

.track-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.track-rate-pill,
.track-status-pill {
  background: rgba(59, 130, 246, 0.1);
  color: #1d4ed8;
  border: none;
}

.track-progress {
  margin-top: 1rem;
  height: 10px;
  border-radius: 999px;
  background: rgba(226, 232, 240, 0.8);
  overflow: hidden;
}

.track-progress span {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
  border-radius: 999px;
  transition: width 1s cubic-bezier(0.4, 0, 0.2, 1);
}

.result-panel {
  padding: 2.5rem;
}

.section-head {
  margin-bottom: 2rem;
}

.subject-grid {
  display: grid;
  grid-template-columns: repeat(var(--subject-columns, 3), minmax(0, 1fr));
  gap: 1.5rem;
}

.subject-card {
  padding: 1.8rem;
  border-radius: 16px;
  border: 1px solid var(--glass-border);
  background: rgba(248, 250, 252, 0.6);
  display: grid;
  gap: 1rem;
  transition: var(--transition-base);
}

.subject-card:hover {
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.05);
}

.subject-card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.subject-card-top strong {
  font-size: 1.15rem;
  font-weight: 800;
}

.subject-card-top span {
  font-weight: 800;
  color: var(--card-accent);
}

.subject-progress {
  height: 6px;
  background: #e2e8f0;
  border-radius: 999px;
  overflow: hidden;
}

.subject-progress span {
  display: block;
  height: 100%;
  background: var(--card-accent);
}

.heatmap-shell,
.subjective-band {
  padding: 2.5rem;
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
  border-radius: 12px;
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
  padding: 1.8rem;
  border-radius: 16px;
  border: 1px solid var(--glass-border);
  background: rgba(255, 255, 255, 0.8);
  display: grid;
  gap: 1.2rem;
  cursor: pointer;
  transition: var(--transition-base);
}

.subjective-archive-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 16px 32px rgba(15, 23, 42, 0.08);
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
}

@media (max-width: 600px) {
  .dual-track-grid {
    grid-template-columns: 1fr;
  }
}
</style>


