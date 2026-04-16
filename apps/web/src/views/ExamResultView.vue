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
  wrongObjectiveCount,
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
    <div v-if="loading && !result?.session" class="result-state loading">正在加载本场模拟结果...</div>
    <div v-else-if="errorText && !result?.session" class="result-state error">
      <strong>结果加载失败</strong>
      <p>{{ errorText }}</p>
      <span class="state-hint">系统会自动重试，请稍候。</span>
    </div>

    <template v-else-if="result?.session">
      <header class="result-head">
        <div class="result-head-row">
          <LearningBackButton class="page-back-btn" label="返回" @click="goBackToMockExam" />
          <span v-if="currentExamWorkspaceCard?.title" class="result-workspace-pill">{{ currentExamWorkspaceCard.title }}</span>
          <h2>真题模考结果</h2>
          <span v-if="result?.session?.year" class="result-session-chip">{{ `${result.session.year} 年真题模考` }}</span>
        </div>
        <p v-if="durationSummaryText" class="result-duration-summary">{{ durationSummaryText }}</p>
      </header>

      <section class="result-top-stage">
        <section v-if="pageHeroMode === 'processing'" class="hero-score-card processing-hero-card">
          <div class="processing-hero-main">
            <div class="processing-status-pill">
              <span class="processing-status-dot" aria-hidden="true"></span>
              <span>AI 导师深度批阅中...</span>
            </div>
            <div class="processing-copy-stack">
              <h3 class="processing-hero-title">主观题正在批改中</h3>
              <p class="processing-hero-highlight">客观题成绩已生成，结果会自动更新</p>
              <p class="processing-hero-description">
                系统正在整理主观题结果，并陆续生成每道题的批改反馈。
              </p>
            </div>
            <div class="processing-chip-row">
              <span class="processing-chip">
                <small>客观题初审得分</small>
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
                type="button"
                class="hero-action-btn hero-action-btn-secondary"
                :disabled="wrongObjectiveCount === 0"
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
                type="button"
                class="hero-action-btn hero-action-btn-secondary"
                :disabled="wrongObjectiveCount === 0"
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
              <span class="legend-line objective">部分题目结果暂未生成</span>
              <span class="legend-line subjective">可先查看已完成部分</span>
            </div>
          </div>
        </section>
      </section>

      <section class="result-summary-grid dual-track-grid">
        <article class="track-card summary-card objective-track-card">
          <div class="track-card-head">
            <small>客观题攻坚表现</small>
            <span class="track-rate-pill">{{ `${result.summary.objectiveAccuracy}%` }} 正确率</span>
          </div>
          <div class="track-score-row">
            <strong>{{ `${result.session.objectiveScore}/${result.session.objectiveTotalScore}` }}</strong>
          </div>
          <p>客观题成绩已经汇总，这部分结果会直接计入本场总分。</p>
          <div class="track-progress" aria-hidden="true">
            <span :style="{ width: `${objectiveRatio}%` }"></span>
          </div>
        </article>

        <article class="track-card summary-card subjective-track-card">
          <div class="track-card-head">
            <small>主观题待复盘</small>
            <span class="track-status-pill">诊断摘要</span>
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
            <span class="section-badge">全卷综合统计</span>
          </div>
          <span>按本次试卷的题目分布查看整体答题情况</span>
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
            <h3>客观题答题明细（1-40）</h3>
            <span>保留整卷客观题作答情况，便于快速查看解析。</span>
          </div>
        </div>
        <div class="heatmap-shell objective-shell">
          <div class="heatmap-block-head">
            <div>
              <h4>客观题作答情况</h4>
              <span>绿色为答对，红色为答错，灰色为未作答。</span>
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
          <div v-else class="empty-tip result-list-empty">当前还没有可展示的客观题作答情况。</div>
        </div>
      </section>

      <section class="result-section subjective-archive-section">
        <div class="section-head">
          <div>
            <h3>主观题智能档案</h3>
            <span>按每道题的当前结果整理主观题反馈，便于快速定位需要回看的内容。</span>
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
                  {{ isRetryingSubjectiveOcr(item.questionUid) ? '正在重新识别...' : '重新识别原图' }}
                </button>
              </article>
          </div>
          <div v-else class="empty-tip result-list-empty">当前还没有可展示的主观题结果。</div>
        </div>
      </section>

      <div class="result-exit-actions">
        <button type="button" class="result-exit-btn" @click="goBackToMockExam">返回真题模考首页</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.exam-result-view {
  --result-surface: #f6f8fb;
  --result-card: #ffffff;
  --result-border: rgba(148, 163, 184, 0.14);
  --result-shadow: 0 18px 44px rgba(15, 23, 42, 0.06), 0 2px 8px rgba(15, 23, 42, 0.04);
  --result-shadow-soft: 0 10px 28px rgba(15, 23, 42, 0.05), 0 1px 3px rgba(15, 23, 42, 0.04);
  width: min(1108px, calc(100% - 40px));
  margin: 0 auto;
  padding: 2.75rem 0 4rem;
  display: grid;
  gap: 1.5rem;
  color: #0f172a;
  background: var(--result-surface);
}

.result-state {
  border-radius: 8px;
  padding: 1.4rem 1.5rem;
  background: var(--result-card);
  border: 1px solid var(--result-border);
  box-shadow: var(--result-shadow-soft);
}

.result-state strong {
  font-size: 1rem;
  font-weight: 700;
}

.result-state p,
.result-state .state-hint {
  margin: 0.4rem 0 0;
  color: #64748b;
}

.result-top-stage,
.track-card,
.result-panel,
.heatmap-shell,
.subjective-band {
  background: var(--result-card);
  border: 1px solid var(--result-border);
  border-radius: 8px;
  box-shadow: var(--result-shadow);
}

.result-top-stage {
  padding: 1.85rem 1.9rem;
}

.result-head {
  display: grid;
  gap: 0.9rem;
  max-width: 58rem;
  margin-bottom: 0.5rem;
}

.result-head-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.result-head-row h2 {
  margin: 0;
  font-size: clamp(2rem, 4vw, 2.8rem);
  font-weight: 700;
  letter-spacing: 0;
  color: #0f172a;
}

.result-head p {
  margin: 0;
  max-width: 50rem;
  color: #64748b;
  font-size: 0.88rem;
  line-height: 1.6;
}

.result-duration-summary {
  color: #475569;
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
  gap: 0.35rem;
  min-height: 2rem;
  padding: 0.4rem 0.8rem;
  background: #f8fafc;
  border: 1px solid rgba(148, 163, 184, 0.18);
  color: #475569;
  font-size: 0.84rem;
  font-weight: 600;
  box-shadow: none;
}

.processing-status-pill,
.hero-eyebrow,
.section-badge {
  width: fit-content;
  min-height: 1.95rem;
  padding: 0.38rem 0.78rem;
  background: rgba(59, 130, 246, 0.08);
  color: #2563eb;
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0;
}

.hero-score-card {
  display: grid;
  gap: 2.5rem;
  padding: 0;
  border-radius: 0;
  background: transparent;
  border: 0;
}

.processing-hero-card {
  grid-template-columns: minmax(0, 1.35fr) minmax(240px, 0.85fr);
  align-items: center;
}

.processing-hero-main,
.processing-copy-stack,
.hero-score-main,
.hero-score-stack,
.hero-status-stack,
.hero-ring-card {
  display: grid;
  gap: 0.75rem;
}

.processing-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
}

.processing-status-dot {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  background: #ef4444;
  box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.25);
  animation: processingStatusPulse 1.8s ease-in-out infinite;
}

.processing-hero-title,
.hero-major-title {
  margin: 0;
  font-size: clamp(2rem, 4vw, 2.9rem);
  line-height: 1.08;
  font-weight: 700;
  color: #0f172a;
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
  color: #64748b;
}

.processing-hero-highlight,
.hero-kicker {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: #334155;
}

.processing-hero-description,
.hero-description {
  margin: 0;
  max-width: 40rem;
  font-size: 0.9rem;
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
  gap: 0.75rem;
}

.hero-action-row {
  align-items: center;
  margin-top: 0.3rem;
}

.hero-action-btn {
  min-height: 2.75rem;
  padding: 0.7rem 1.15rem;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.18);
  background: #ffffff;
  color: #0f172a;
  font-size: 0.92rem;
  font-weight: 700;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease, background-color 0.18s ease;
}

.hero-action-btn-primary {
  border-color: color-mix(in srgb, var(--card-accent) 30%, #ffffff 70%);
  background: var(--card-accent);
  color: #ffffff;
  box-shadow: 0 12px 26px color-mix(in srgb, var(--card-accent) 24%, transparent);
}

.hero-action-btn-secondary {
  background: #f8fafc;
}

.hero-action-btn:hover {
  transform: translateY(-1px);
  box-shadow: var(--result-shadow-soft);
}

.hero-action-btn-primary:hover {
  background: color-mix(in srgb, var(--card-accent) 92%, #ffffff);
}

.hero-action-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
  transform: none;
  box-shadow: none;
}

.processing-chip {
  justify-content: space-between;
  min-width: min(100%, 13.5rem);
  padding-inline: 0.95rem;
  background: #ffffff;
}

.processing-chip small {
  color: #94a3b8;
  font-size: 0.74rem;
  font-weight: 600;
}

.processing-chip strong {
  color: #0f172a;
  font-size: 0.95rem;
  font-weight: 700;
}

.processing-hero-visual {
  display: grid;
  place-items: center;
}

.processing-visual-wrap {
  display: grid;
  grid-template-columns: auto auto;
  align-items: center;
  gap: 1.2rem;
}

.processing-orbit {
  position: relative;
  width: 190px;
  height: 190px;
  display: grid;
  place-items: center;
}

.processing-orbit-halo {
  position: absolute;
  inset: 8%;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(191, 219, 254, 0.24), transparent 72%);
  animation: processingHaloPulse 3s ease-in-out infinite;
}

.processing-orbit-halo.halo-two {
  inset: 0;
  animation-delay: -1.2s;
}

.processing-orbit-ring {
  position: relative;
  width: 142px;
  height: 142px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(96, 165, 250, 0.18);
  box-shadow: 0 14px 30px rgba(59, 130, 246, 0.12);
}

.processing-orbit-gloss {
  position: absolute;
  inset: 10px;
  border-radius: 50%;
  border: 1px solid rgba(148, 163, 184, 0.16);
}

.processing-core {
  position: relative;
  width: 58px;
  height: 58px;
  display: grid;
  place-items: center;
}

.processing-core-ping {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: rgba(96, 165, 250, 0.22);
  animation: processingCorePulse 2.4s ease-out infinite;
}

.processing-core-ping.ping-two {
  animation-delay: -1.2s;
}

.processing-core-dot {
  position: relative;
  z-index: 1;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: linear-gradient(180deg, #60a5fa, #2563eb);
  box-shadow: 0 0 0 8px rgba(96, 165, 250, 0.16);
}

.processing-energy-stack {
  display: grid;
  gap: 0.8rem;
}

.processing-energy-line {
  height: 8px;
  border-radius: 999px;
  background: linear-gradient(90deg, rgba(191, 219, 254, 0.18), rgba(99, 102, 241, 0.8));
  animation: processingLineFloat 2.6s ease-in-out infinite;
}

.processing-energy-line.line-one { width: 92px; }
.processing-energy-line.line-two { width: 74px; animation-delay: -0.4s; }
.processing-energy-line.line-three { width: 108px; animation-delay: -0.8s; }
.processing-energy-line.line-four { width: 66px; animation-delay: -1.2s; }

.hero-score-main {
  align-content: start;
  justify-items: start;
}

.result-hero-body {
  grid-template-columns: minmax(0, 1.2fr) minmax(220px, 0.8fr);
  align-items: center;
}

.hero-score-main small,
.track-card-head small,
.archive-question-meta,
.subjective-band-head span,
.heatmap-block-head h4,
.section-head h3,
.section-title-group h3 {
  font-size: 0.82rem;
  font-weight: 700;
  color: #475569;
}

.hero-score-main.mode-graded .hero-score-stack,
.hero-score-main.mode-processing .hero-status-stack,
.hero-score-main.mode-failed .hero-status-stack {
  gap: 0.4rem;
}

.hero-score-main.mode-graded .hero-meta-row {
  margin-top: 0.6rem;
}

.hero-score-value,
.track-score-row strong {
  font-size: clamp(3rem, 7vw, 4.8rem);
  line-height: 0.95;
  font-weight: 800;
  letter-spacing: -0.04em;
  color: #0f172a;
}

.hero-score-value span {
  font-size: 0.45em;
  color: #64748b;
}

.hero-status-value {
  font-size: clamp(1.9rem, 5vw, 3rem);
  line-height: 1.05;
  font-weight: 700;
  color: #0f172a;
}

.hero-meta-chip {
  min-height: 0;
  padding: 0;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.22rem;
  background: transparent;
  border: 0;
  box-shadow: none;
  border-radius: 0;
}

.hero-meta-chip small {
  color: #94a3b8;
  font-size: 0.74rem;
  font-weight: 600;
}

.hero-meta-chip strong {
  color: #0f172a;
  font-size: 1rem;
}

.hero-ring-card {
  align-self: stretch;
  align-content: center;
  justify-items: center;
  padding: 0;
  background: transparent;
  border-radius: 0;
  border: 0;
}

.hero-meta-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, max-content));
  gap: 0.9rem 2rem;
  width: min(100%, 30rem);
}

.score-ring,
.failed-badge-shell {
  width: 176px;
  height: 176px;
  display: grid;
  place-items: center;
}

.score-ring {
  padding: 10px;
  border-radius: 50%;
}

.score-ring-inner,
.failed-badge-core {
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: #ffffff;
  border: 1px solid rgba(148, 163, 184, 0.14);
  color: #0f172a;
}

.score-ring-inner small {
  color: #94a3b8;
  font-size: 0.76rem;
}

.score-ring-inner strong {
  font-size: 2rem;
  font-weight: 800;
  letter-spacing: -0.04em;
}

.failed-badge-shell {
  border-radius: 50%;
  background: rgba(239, 68, 68, 0.08);
}

.failed-badge-core {
  width: 132px;
  height: 132px;
  font-size: 3rem;
  font-weight: 800;
  color: #dc2626;
}

.score-ring-legend {
  display: grid;
  justify-items: center;
  gap: 0.55rem;
  width: 100%;
}

.legend-line {
  min-height: 0;
  padding: 0;
  background: transparent;
  border: 0;
  color: #64748b;
}

.legend-line.objective::before,
.legend-line.subjective::before {
  content: '';
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  display: inline-block;
  margin-right: 0.4rem;
}

.legend-line.objective::before { background: var(--card-accent); }
.legend-line.subjective::before { background: var(--card-illustration-alt); }
.score-ring-legend.muted .legend-line { color: #94a3b8; }
.legend-chip.correct { background: #dcfce7; color: #166534; border-color: rgba(34, 197, 94, 0.14); }
.legend-chip.wrong { background: #fee2e2; color: #991b1b; border-color: rgba(239, 68, 68, 0.14); }
.legend-chip.unanswered { background: #e2e8f0; color: #475569; border-color: rgba(148, 163, 184, 0.18); }

.result-summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.5rem;
}

.dual-track-grid {
  background: transparent;
}

.track-card {
  padding: 1.6rem;
  display: grid;
  gap: 0.72rem;
}

.track-card-head,
.track-score-row,
.subject-card-top,
.archive-card-head,
.subjective-band-head,
.heatmap-block-head,
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
}

.track-card-head {
  align-items: flex-start;
}

.track-card-head small {
  font-size: 0.88rem;
}

.track-card p,
.subject-card p,
.track-overview-text,
.archive-summary,
.archive-feedback,
.archive-hint,
.result-list-empty {
  margin: 0;
  font-size: 0.88rem;
  line-height: 1.6;
}

.track-card .track-progress {
  margin-top: 0.1rem;
}

.track-progress,
.subject-progress {
  width: 100%;
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: #e2e8f0;
}

.track-progress span,
.subject-progress span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--card-accent), var(--card-illustration-alt));
}

.track-overview-text {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
}

.track-overview-dot {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: var(--card-accent);
}

.result-panel,
.heatmap-shell,
.subjective-band {
  padding: 1.6rem;
}

.section-head {
  margin-bottom: 1.1rem;
}

.section-head h3,
.subjective-band-head h3,
.heatmap-block-head h4 {
  margin: 0;
  font-size: 1.05rem;
  color: #0f172a;
}

.section-head span,
.subjective-band-head span,
.heatmap-block-head span {
  display: block;
  font-size: 0.88rem;
  line-height: 1.6;
}

.subject-grid {
  display: grid;
  grid-template-columns: repeat(var(--subject-columns), minmax(0, 1fr));
  gap: 1rem;
}

.subject-card {
  display: grid;
  gap: 0.8rem;
  padding: 1.2rem;
  background: #f8fafc;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.12);
}

.subject-card-top strong,
.archive-card-head strong,
.archive-title-stack strong {
  font-size: 0.98rem;
  color: #0f172a;
}

.subject-card-top span {
  color: var(--card-accent);
  font-size: 0.88rem;
  font-weight: 700;
}

.objective-detail-section {
  display: grid;
  gap: 1rem;
}

.secondary-btn,
.ghost-action-btn,
.retry-ocr-btn,
.result-exit-btn {
  min-height: 2.65rem;
  padding: 0.72rem 1.12rem;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.18);
  background: #ffffff;
  color: #0f172a;
  font-size: 0.92rem;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, background-color 0.18s ease, border-color 0.18s ease;
}

.secondary-btn:hover,
.ghost-action-btn:hover,
.retry-ocr-btn:hover,
.result-exit-btn:hover {
  transform: translateY(-1px);
  box-shadow: var(--result-shadow-soft);
}

.secondary-btn:focus-visible,
.ghost-action-btn:focus-visible,
.retry-ocr-btn:focus-visible,
.result-exit-btn:focus-visible,
.heatmap-cell:focus-visible,
.subjective-archive-card:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--card-accent) 58%, white);
  outline-offset: 2px;
}

.ghost-action-btn {
  background: #f8fafc;
}

.ghost-action-btn:disabled,
.retry-ocr-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
  transform: none;
  box-shadow: none;
}

.heatmap-shell {
  display: grid;
  gap: 1rem;
}

.heatmap-tag {
  background: #f8fafc;
}

.heatmap-grid {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 0.75rem;
}

.heatmap-cell {
  aspect-ratio: 1 / 1;
  min-height: 0;
  display: grid;
  place-items: center;
  width: 100%;
  padding: 0.4rem;
  border-radius: 12px;
  border: 0;
  box-shadow: none !important;
  font-size: 1rem;
  font-weight: 700;
  color: #334155;
  transition: transform 0.18s ease;
}

.heatmap-cell:hover {
  transform: translateY(-1px);
}

.heatmap-cell.correct {
  background: #dcfce7;
  color: #166534;
}

.heatmap-cell.wrong {
  background: #fee2e2;
  color: #991b1b;
}

.heatmap-cell.pending,
.heatmap-cell.unanswered {
  background: #f1f5f9;
  color: #64748b;
}

.subjective-band {
  padding: 0;
  display: grid;
  gap: 0;
  background: transparent;
  border: 0;
  box-shadow: none;
}

.subjective-archive-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 1rem;
}

.subjective-card {
  display: grid;
  gap: 0.95rem;
  padding: 1.35rem;
  background: #ffffff !important;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.14);
  box-shadow: var(--result-shadow-soft);
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.subjective-archive-card {
  cursor: pointer;
}

.subjective-archive-card:hover {
  transform: translateY(-1px);
  box-shadow: var(--result-shadow);
}

.subjective-card.subjective-high,
.subjective-card.subjective-mid,
.subjective-card.subjective-low,
.subjective-card.subjective-processing,
.subjective-card.subjective-pending,
.subjective-card.subjective-failed {
  background: #ffffff !important;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
}

.archive-card-head {
  align-items: flex-start;
}

.subjective-card-top,
.archive-card-top,
.archive-question-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.archive-question-label {
  justify-content: flex-start;
}

.archive-question-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 2.4rem;
  min-width: 2.8rem;
  padding: 0.4rem 0.7rem;
  border-radius: 8px;
  background: rgba(59, 130, 246, 0.08);
  color: var(--card-accent);
  font-size: 0.88rem;
  font-weight: 700;
}

.archive-subject-badge {
  display: inline-flex;
  align-items: center;
  min-height: 2rem;
  padding: 0.35rem 0.75rem;
  border-radius: 999px;
  background: #f8fafc;
  border: 1px solid rgba(148, 163, 184, 0.14);
  color: #475569;
  font-size: 0.82rem;
  font-weight: 600;
}

.archive-score-wrap {
  display: flex;
  align-items: baseline;
  justify-content: flex-start;
  gap: 0.75rem;
}

.archive-score-wrap strong {
  font-size: 2.25rem;
  font-weight: 800;
  letter-spacing: -0.04em;
  color: #0f172a;
}

.archive-score-wrap.failed strong {
  color: #dc2626;
}

.archive-footer {
  display: grid;
  justify-items: start;
  gap: 0.48rem;
}

.archive-title-stack {
  display: grid;
  gap: 0.55rem;
}

.archive-question-meta {
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
}

.archive-question-index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 2rem;
  min-height: 2rem;
  padding: 0 0.55rem;
  border-radius: 8px;
  background: rgba(59, 130, 246, 0.08);
  color: var(--card-accent);
  font-weight: 700;
}

.archive-score-pill {
  display: inline-flex;
  align-items: baseline;
  gap: 0.1rem;
  font-size: 1.5rem;
  font-weight: 800;
  letter-spacing: -0.04em;
  color: #0f172a;
}

.archive-score-pill span {
  font-size: 0.55em;
  color: #64748b;
}

.archive-meta-row {
  align-items: center;
}

.archive-tag {
  justify-self: start;
  width: fit-content;
}

.archive-tag.tone-success { background: rgba(34, 197, 94, 0.1); color: #166534; border-color: rgba(34, 197, 94, 0.14); }
.archive-tag.tone-warning { background: rgba(245, 158, 11, 0.12); color: #92400e; border-color: rgba(245, 158, 11, 0.16); }
.archive-tag.tone-danger { background: rgba(239, 68, 68, 0.1); color: #991b1b; border-color: rgba(239, 68, 68, 0.14); }
.archive-tag.tone-info { background: rgba(59, 130, 246, 0.1); color: #1d4ed8; border-color: rgba(59, 130, 246, 0.14); }
.archive-tag.tone-neutral { background: rgba(148, 163, 184, 0.12); color: #475569; border-color: rgba(148, 163, 184, 0.16); }

.retry-ocr-btn {
  width: fit-content;
  background: #f8fafc;
}

.result-list-empty {
  padding: 1rem 0;
}

.result-exit-actions {
  margin-top: 0.25rem;
  display: flex;
  justify-content: center;
}

.result-exit-btn {
  border: 0;
  background: var(--card-accent);
  color: #ffffff;
  box-shadow: 0 12px 26px color-mix(in srgb, var(--card-accent) 24%, transparent);
  padding: 0.85rem 2rem;
  font-size: 0.98rem;
}

.result-exit-btn:hover {
  background: color-mix(in srgb, var(--card-accent) 92%, #ffffff);
}

@keyframes processingStatusPulse {
  0%,
  100% {
    transform: scale(0.92);
    opacity: 0.72;
  }
  50% {
    transform: scale(1.08);
    opacity: 1;
  }
}

@keyframes processingHaloPulse {
  0%,
  100% {
    transform: scale(0.96);
    opacity: 0.48;
  }
  50% {
    transform: scale(1.03);
    opacity: 0.88;
  }
}

@keyframes processingCorePulse {
  0% {
    transform: scale(0.4);
    opacity: 0.72;
  }
  80% {
    transform: scale(1.65);
    opacity: 0;
  }
  100% {
    transform: scale(1.65);
    opacity: 0;
  }
}

@keyframes processingLineFloat {
  0%,
  100% {
    transform: translateY(0);
    opacity: 0.55;
  }
  50% {
    transform: translateY(-4px);
    opacity: 0.95;
  }
}

@media (prefers-reduced-motion: reduce) {
  .processing-status-dot,
  .processing-orbit-halo,
  .processing-core-ping,
  .processing-energy-line {
    animation: none !important;
  }

  .subjective-archive-card,
  .secondary-btn,
  .ghost-action-btn,
  .retry-ocr-btn,
  .result-exit-btn,
  .heatmap-cell {
    transition: none;
  }
}

@media (max-width: 960px) {
  .exam-result-view {
    width: min(100%, calc(100% - 24px));
    padding-top: 1.5rem;
  }

  .result-hero-body,
  .processing-hero-card,
  .result-summary-grid {
    grid-template-columns: 1fr;
  }

  .hero-ring-card {
    order: 2;
  }

  .hero-score-main {
    order: 1;
  }

  .subject-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .heatmap-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .exam-result-view {
    width: min(100%, calc(100% - 16px));
    gap: 1rem;
    padding-bottom: 2.5rem;
  }

  .result-top-stage,
  .track-card,
  .result-panel,
  .heatmap-shell,
  .subjective-band {
    padding: 1.15rem;
  }

  .subjective-band {
    padding: 0;
  }

  .result-head-row,
  .section-head,
  .track-card-head,
  .track-score-row,
  .subject-card-top,
  .archive-card-head,
  .subjective-band-head,
  .heatmap-block-head {
    align-items: flex-start;
    flex-direction: column;
  }

  .processing-visual-wrap {
    grid-template-columns: 1fr;
    justify-items: center;
  }

  .processing-orbit {
    width: 164px;
    height: 164px;
  }

  .processing-orbit-ring {
    width: 124px;
    height: 124px;
  }

  .processing-energy-stack {
    width: 100%;
    justify-items: center;
  }

  .score-ring,
  .failed-badge-shell {
    width: 152px;
    height: 152px;
  }

  .subjective-card-top,
  .archive-card-top,
  .archive-score-wrap {
    align-items: flex-start;
    flex-direction: column;
  }

  .subject-grid,
  .subjective-archive-grid {
    grid-template-columns: 1fr;
  }

  .hero-meta-row {
    grid-template-columns: 1fr;
    width: 100%;
    gap: 0.65rem;
  }

  .heatmap-grid {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }

  .heatmap-actions {
    width: 100%;
  }

  .secondary-btn,
  .ghost-action-btn {
    flex: 1 1 100%;
  }

  .processing-chip {
    width: 100%;
  }
}
</style>

