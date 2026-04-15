<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import LearningBackButton from '../components/LearningBackButton.vue'
import ExamWorkspaceIllustration from '../components/workspace/ExamWorkspaceIllustration.vue'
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
  hasActiveSubjectiveGrading,
  subjectiveStatusSummary,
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
      <section class="result-top-stage">
        <header class="result-head">
          <div class="result-head-row">
            <LearningBackButton class="page-back-btn" label="返回" @click="goBackToMockExam" />
            <span v-if="currentExamWorkspaceCard?.title" class="result-workspace-pill">{{ currentExamWorkspaceCard.title }}</span>
            <h2>真题模考结果</h2>
            <span v-if="result?.session?.year" class="result-session-chip">{{ `${result.session.year} 年真题模考` }}</span>
          </div>
          <p>
            客观题成绩已经生成，主观题结果会在这里持续更新。
            <template v-if="hasActiveSubjectiveGrading">结果会自动更新，你可以先查看已出分题目。</template>
            <template v-else-if="subjectiveStatusSummary.failed > 0">部分主观题结果暂未生成，你仍可先查看已经完成的部分。</template>
            <template v-else>本场模拟结果已完整生成，可继续查看各题表现与复盘内容。</template>
          </p>
          <p v-if="durationSummaryText" class="result-duration-summary">{{ durationSummaryText }}</p>
        </header>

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
          </div>

          <div v-if="currentExamWorkspaceCard?.iconKey" class="hero-stage-art" aria-hidden="true">
            <span class="hero-stage-art-halo"></span>
            <ExamWorkspaceIllustration
              :icon-key="currentExamWorkspaceCard.iconKey"
              :id-prefix="`result-hero-${route.query?.exam || 'default'}`"
              class="hero-stage-illustration"
            />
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
          <div class="heatmap-actions">
            <button type="button" class="secondary-btn" @click="startReview('all')">查看全卷解析</button>
            <button
              type="button"
              class="ghost-action-btn"
              :disabled="wrongObjectiveCount === 0"
              @click="startReview('wrong_only')"
            >
              仅查看错题解析
            </button>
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
                    <span class="archive-question-pill heatmap-cell subjective">{{ item.questionId }}</span>
                    <small>第 {{ item.questionId }} 题</small>
                  </div>
                  <span class="archive-subject-badge">{{ item.subjectBadge }}</span>
                </div>
                <div class="archive-score-wrap" :class="{ failed: item.variant === 'failed' }">
                  <strong>{{ item.statusText }}</strong>
                </div>
                <span class="archive-tag" :class="`tone-${item.diagnosisTone}`">{{ item.diagnosisTag }}</span>
                <p class="archive-summary">{{ item.archiveSummary }}</p>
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
  display: grid;
  gap: 0.95rem;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.08), transparent 18%),
    linear-gradient(180deg, #f8fafc 0%, #f1f5f9 42%, #f8fafc 100%);
}

.result-top-stage {
  border: 1px solid rgba(255, 255, 255, 0.84);
  border-radius: 28px;
  padding: 1rem 1.12rem 1.18rem;
  background:
    radial-gradient(circle at top left, color-mix(in srgb, var(--card-accent) 14%, #ffffff 86%), transparent 28%),
    radial-gradient(circle at 86% 18%, color-mix(in srgb, var(--card-illustration-end) 12%, #ffffff 88%), transparent 24%),
    linear-gradient(135deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 18px 40px rgba(15, 23, 42, 0.055);
  backdrop-filter: blur(18px);
  display: grid;
  gap: 1rem;
}

.result-head {
  padding: 0 0 1rem;
  border-bottom: 1px solid rgba(226, 232, 240, 0.78);
}

.result-head-row {
  display: flex;
  align-items: center;
  gap: 0.62rem;
  flex-wrap: wrap;
}

.result-head h2 {
  margin: 0;
  color: #0f172a;
  font-size: 1.22rem;
  line-height: 1.2;
}

.result-workspace-pill {
  display: inline-flex;
  align-items: center;
  min-height: 1.9rem;
  padding: 0.26rem 0.68rem;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--card-accent) 14%, rgba(255, 255, 255, 0.86) 86%);
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
  font-size: 0.74rem;
  font-weight: 800;
}

.result-head p {
  margin: 0.42rem 0 0;
  color: #475569;
  font-size: 0.89rem;
  line-height: 1.62;
}

.result-duration-summary {
  color: var(--card-accent-strong);
  font-weight: 600;
}

.result-session-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.3rem 0.62rem;
  border: 1px solid rgba(255, 255, 255, 0.76);
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
  font-size: 0.76rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
}

.result-state {
  border: 1px solid rgba(255, 255, 255, 0.82);
  border-radius: 20px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.88) 100%);
  padding: 1rem 1.1rem;
  color: #334155;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 16px 32px rgba(15, 23, 42, 0.05);
}

.result-state.error {
  border-color: rgba(254, 202, 202, 0.92);
  background:
    radial-gradient(circle at top right, rgba(254, 202, 202, 0.24), transparent 28%),
    linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(255, 255, 255, 0.92) 100%);
}

.result-state p {
  margin: 0.3rem 0 0;
}

.state-hint {
  display: inline-flex;
  margin-top: 0.8rem;
  color: #64748b;
  font-size: 0.82rem;
}

.result-summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0;
}

.dual-track-grid {
  align-items: stretch;
  overflow: hidden;
  border: 1px solid rgba(226, 232, 240, 0.72);
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.78) 0%, rgba(248, 250, 252, 0.7) 100%);
}

.hero-score-card {
  padding: 0;
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) auto;
  gap: 1.2rem;
  align-items: center;
}

.result-hero-body {
  grid-template-columns: minmax(0, 1.18fr) minmax(108px, 0.62fr) auto;
}

.processing-hero-card {
  position: relative;
  overflow: hidden;
  border-color: rgba(191, 219, 254, 0.88);
  background:
    radial-gradient(circle at 12% 24%, rgba(96, 165, 250, 0.18), transparent 28%),
    radial-gradient(circle at 78% 32%, rgba(99, 102, 241, 0.18), transparent 26%),
    linear-gradient(90deg, rgba(239, 246, 255, 0.92) 0%, rgba(238, 242, 255, 0.84) 54%, rgba(255, 255, 255, 0.96) 100%);
  box-shadow:
    0 22px 48px rgba(96, 165, 250, 0.12),
    inset 0 1px 0 rgba(255, 255, 255, 0.82);
  grid-template-columns: minmax(0, 1.55fr) minmax(260px, 0.85fr);
  gap: 1.6rem;
}

.hero-stage-art {
  position: relative;
  width: 100%;
  min-height: 188px;
  display: grid;
  place-items: center;
}

.hero-stage-art-halo {
  position: absolute;
  inset: 18px;
  border-radius: 999px;
  background:
    radial-gradient(circle, color-mix(in srgb, var(--card-accent) 16%, #ffffff 84%) 0%, rgba(255, 255, 255, 0.08) 56%, rgba(255, 255, 255, 0) 78%),
    radial-gradient(circle at 56% 42%, rgba(255, 255, 255, 0.9) 0%, rgba(255, 255, 255, 0.08) 28%, rgba(255, 255, 255, 0) 68%);
}

.hero-stage-illustration {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 132px;
  filter: drop-shadow(0 14px 22px rgba(15, 23, 42, 0.08));
}

.processing-hero-card::before {
  content: '';
  position: absolute;
  inset: 1px;
  border-radius: inherit;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.68) 0%, rgba(255, 255, 255, 0.34) 100%);
  pointer-events: none;
}

.processing-hero-main,
.processing-hero-visual {
  position: relative;
  z-index: 1;
}

.processing-hero-main {
  display: grid;
  gap: 1rem;
  align-content: center;
}

.processing-status-pill {
  display: inline-flex;
  width: fit-content;
  align-items: center;
  gap: 0.58rem;
  padding: 0.48rem 0.86rem;
  border-radius: 999px;
  background: rgba(239, 246, 255, 0.86);
  color: #2563eb;
  font-size: 0.82rem;
  font-weight: 800;
  letter-spacing: 0.01em;
  box-shadow: inset 0 0 0 1px rgba(191, 219, 254, 0.72);
}

.processing-status-dot {
  width: 0.62rem;
  height: 0.62rem;
  border-radius: 999px;
  background: #ef4444;
  box-shadow: 0 0 0 6px rgba(254, 202, 202, 0.55);
  animation: processingStatusPulse 1.8s ease-in-out infinite;
}

.processing-copy-stack {
  display: grid;
  gap: 0.42rem;
}

.processing-hero-title {
  margin: 0;
  max-width: none;
  color: #0f172a;
  font-size: clamp(1.72rem, 3.2vw, 2.45rem);
  line-height: 1.14;
  letter-spacing: -0.035em;
  font-weight: 800;
  white-space: nowrap;
}

.processing-hero-highlight {
  margin: 0;
  color: #334155;
  font-size: 1rem;
  line-height: 1.55;
  font-weight: 700;
}

.processing-hero-description {
  margin: 0;
  max-width: 42rem;
  color: #475569;
  font-size: 0.94rem;
  line-height: 1.72;
}

.processing-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.7rem;
}

.processing-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.48rem;
  padding: 0.44rem 0.92rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(219, 234, 254, 0.82);
  box-shadow: 0 12px 28px rgba(148, 163, 184, 0.1);
  backdrop-filter: blur(10px);
}

.processing-chip small {
  color: #64748b;
  font-size: 0.76rem;
  font-weight: 700;
}

.processing-chip strong {
  color: #0f172a;
  font-size: 0.9rem;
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
  gap: 1.15rem;
}

.processing-orbit {
  position: relative;
  width: 196px;
  height: 196px;
  display: grid;
  place-items: center;
}

.processing-orbit-halo {
  position: absolute;
  border-radius: 999px;
  pointer-events: none;
}

.processing-orbit-halo.halo-one {
  inset: 0;
  background: radial-gradient(circle, rgba(96, 165, 250, 0.18) 0%, rgba(99, 102, 241, 0.08) 50%, rgba(255, 255, 255, 0) 72%);
  filter: blur(4px);
  animation: processingHaloPulse 3s ease-in-out infinite;
}

.processing-orbit-halo.halo-two {
  inset: 18px;
  border: 1px solid rgba(147, 197, 253, 0.4);
  box-shadow: 0 0 24px rgba(99, 102, 241, 0.12);
}

.processing-orbit-ring {
  position: relative;
  width: 148px;
  height: 148px;
  border-radius: 999px;
  display: grid;
  place-items: center;
  background:
    radial-gradient(circle at 35% 35%, rgba(255, 255, 255, 0.98) 0%, rgba(239, 246, 255, 0.94) 48%, rgba(219, 234, 254, 0.78) 100%);
  border: 2px solid rgba(96, 165, 250, 0.48);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 0 0 12px rgba(219, 234, 254, 0.44),
    0 0 40px rgba(96, 165, 250, 0.18);
}

.processing-orbit-gloss {
  position: absolute;
  inset: 10px;
  border-radius: 999px;
  border: 1px solid rgba(147, 197, 253, 0.3);
}

.processing-core {
  position: relative;
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
}

.processing-core-ping {
  position: absolute;
  inset: 0;
  border-radius: 999px;
  background: radial-gradient(circle, rgba(14, 165, 233, 0.35) 0%, rgba(59, 130, 246, 0.12) 62%, rgba(59, 130, 246, 0) 100%);
  animation: processingCorePulse 2.2s ease-out infinite;
}

.processing-core-ping.ping-two {
  animation-delay: 0.8s;
}

.processing-core-dot {
  width: 16px;
  height: 16px;
  border-radius: 999px;
  background: linear-gradient(180deg, #38bdf8 0%, #2563eb 100%);
  box-shadow:
    0 0 0 8px rgba(191, 219, 254, 0.55),
    0 0 22px rgba(37, 99, 235, 0.38);
}

.processing-energy-stack {
  display: grid;
  gap: 0.8rem;
}

.processing-energy-line {
  display: block;
  height: 0.72rem;
  border-radius: 999px;
  background: linear-gradient(90deg, rgba(191, 219, 254, 0.18) 0%, rgba(96, 165, 250, 0.72) 46%, rgba(99, 102, 241, 0.88) 100%);
  box-shadow: 0 10px 18px rgba(96, 165, 250, 0.16);
  animation: processingLineFloat 3s ease-in-out infinite;
}

.processing-energy-line.line-one {
  width: 124px;
}

.processing-energy-line.line-two {
  width: 92px;
  animation-delay: 0.45s;
}

.processing-energy-line.line-three {
  width: 146px;
  animation-delay: 0.9s;
}

.processing-energy-line.line-four {
  width: 108px;
  animation-delay: 1.35s;
}

.hero-score-main {
  display: grid;
  gap: 0.85rem;
}

.hero-kicker {
  margin: 0;
  color: var(--card-accent-strong);
  font-size: 0.9rem;
  font-weight: 700;
  line-height: 1.6;
}

.hero-eyebrow {
  display: inline-flex;
  width: fit-content;
  padding: 0.32rem 0.62rem;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.74);
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
  font-size: 0.74rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
}

.hero-score-stack,
.hero-status-stack {
  display: grid;
  gap: 0.26rem;
}

.hero-score-stack small,
.hero-status-stack small {
  color: #64748b;
  font-size: 0.8rem;
  font-weight: 700;
}

.hero-major-title {
  margin: 0;
  color: #0f172a;
  font-size: clamp(1.6rem, 3.6vw, 2.35rem);
  font-weight: 900;
  line-height: 1.05;
  letter-spacing: -0.03em;
}

.hero-score-value,
.hero-status-value {
  color: #0f172a;
  font-weight: 900;
  line-height: 0.95;
  letter-spacing: -0.04em;
}

.hero-score-value {
  font-size: clamp(3rem, 7vw, 5rem);
}

.hero-score-value span {
  color: #64748b;
  font-size: 0.42em;
  font-weight: 700;
  letter-spacing: 0;
}

.hero-status-value {
  font-size: clamp(1rem, 2.6vw, 1.2rem);
  letter-spacing: 0;
  color: var(--card-accent-strong);
  font-weight: 800;
}

.hero-description {
  margin: 0;
  color: #475569;
  font-size: 0.92rem;
  line-height: 1.7;
  max-width: 52rem;
}

.hero-meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.7rem;
}

.hero-meta-chip {
  display: inline-grid;
  gap: 0.18rem;
  min-width: 132px;
  padding: 0.7rem 0.82rem;
  border-radius: 18px;
  border: 1px solid rgba(255, 255, 255, 0.76);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.86) 0%, rgba(248, 250, 252, 0.8) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.8),
    0 10px 22px rgba(148, 163, 184, 0.06);
}

.hero-meta-chip small {
  color: #64748b;
  font-size: 0.74rem;
  font-weight: 700;
}

.hero-meta-chip strong {
  color: #0f172a;
  font-size: 0.95rem;
}

.hero-ring-card {
  display: grid;
  gap: 0.7rem;
  justify-items: center;
  align-content: center;
}

.score-ring {
  width: 190px;
  height: 190px;
  border-radius: 50%;
  padding: 14px;
  display: grid;
  place-items: center;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
}

.score-ring-inner {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.96);
  display: grid;
  place-items: center;
  text-align: center;
  padding: 1rem;
}

.score-ring-inner small {
  color: #64748b;
  font-size: 0.78rem;
  font-weight: 700;
}

.score-ring-inner strong {
  color: #0f172a;
  font-size: 2rem;
  line-height: 1;
}

.failed-badge-shell {
  width: 190px;
  height: 190px;
  display: grid;
  place-items: center;
}

.failed-badge-core {
  width: 146px;
  height: 146px;
  border-radius: 999px;
  display: grid;
  place-items: center;
  border: 2px solid rgba(239, 68, 68, 0.22);
  background:
    radial-gradient(circle, rgba(254, 226, 226, 0.92) 0%, rgba(255, 255, 255, 0.96) 68%),
    linear-gradient(180deg, #fff7f7 0%, #fff 100%);
  color: #dc2626;
  font-size: 3rem;
  font-weight: 900;
  box-shadow:
    0 0 0 10px rgba(254, 226, 226, 0.65),
    0 0 20px rgba(248, 113, 113, 0.14);
}

.score-ring-legend {
  display: grid;
  gap: 0.3rem;
}

.score-ring-legend.muted .legend-line {
  color: #64748b;
  font-size: 0.8rem;
}

.legend-line {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  color: #334155;
  font-size: 0.82rem;
  font-weight: 700;
}

.legend-line::before {
  content: '';
  width: 0.68rem;
  height: 0.68rem;
  border-radius: 999px;
}

.legend-line.objective::before {
  background: var(--card-accent);
}

.legend-line.subjective::before {
  background: var(--card-illustration-alt);
}

.score-ring-legend.muted .legend-line::before {
  background: #cbd5e1;
}

.primary-btn,
.secondary-btn {
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
  padding: 0.56rem 0.92rem;
  letter-spacing: -0.01em;
}

.primary-btn {
  border: 1px solid color-mix(in srgb, var(--card-accent) 42%, transparent 58%);
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-illustration-end) 56%, var(--card-illustration-alt) 100%);
  color: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 14px 24px color-mix(in srgb, var(--card-accent) 18%, rgba(15, 23, 42, 0.04));
}

.secondary-btn {
  border: 1px solid color-mix(in srgb, var(--card-accent) 10%, rgba(226, 232, 240, 0.9) 90%);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  color: #334155;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 10px 20px rgba(148, 163, 184, 0.08);
}

.ghost-action-btn {
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  padding: 0.56rem 0.92rem;
  border: 1px solid color-mix(in srgb, var(--card-accent) 10%, #dbe3ee 90%);
  background: transparent;
  color: #475569;
}

.ghost-action-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.track-card {
  position: relative;
  overflow: hidden;
  padding: 1.28rem 1.32rem;
  display: grid;
  gap: 0.92rem;
}

.objective-track-card {
  background: color-mix(in srgb, var(--card-accent) 8%, #ffffff 92%);
}

.subjective-track-card {
  border-left: 1px solid rgba(226, 232, 240, 0.72);
  background: color-mix(in srgb, var(--card-illustration-end) 8%, #ffffff 92%);
}

.track-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
}

.track-card-head small {
  color: #334155;
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: 0.01em;
}

.track-rate-pill,
.track-status-pill {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.34rem 0.7rem;
  font-size: 0.72rem;
  font-weight: 800;
}

.track-rate-pill {
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
}

.track-status-pill {
  background: color-mix(in srgb, var(--card-illustration-end) 10%, #ffffff 90%);
  color: var(--card-illustration-end);
}

.track-score-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.track-score-row strong {
  color: #0f172a;
  font-size: clamp(2.35rem, 4.8vw, 3.3rem);
  font-weight: 900;
  line-height: 0.98;
  letter-spacing: -0.05em;
}

.track-card p {
  margin: 0;
  color: #475569;
  font-size: 0.85rem;
  line-height: 1.62;
  max-width: 32rem;
}

.track-progress {
  height: 0.34rem;
  border-radius: 999px;
  background: rgba(191, 219, 254, 0.5);
  overflow: hidden;
}

.track-progress span {
  display: block;
  height: 100%;
  min-width: 0.45rem;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
}

.track-overview-text {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  color: #334155;
}

.track-overview-dot {
  width: 0.58rem;
  height: 0.58rem;
  margin-top: 0.42rem;
  flex: 0 0 auto;
  border-radius: 999px;
  background: linear-gradient(180deg, #818cf8 0%, #2563eb 100%);
  box-shadow: 0 0 0 6px rgba(224, 231, 255, 0.66);
}

.result-panel {
  border: 1px solid rgba(255, 255, 255, 0.82);
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.9) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 18px 38px rgba(15, 23, 42, 0.05);
  padding: 1.05rem 1.1rem;
  display: grid;
  gap: 0.88rem;
}

.result-section {
  display: grid;
  gap: 0.8rem;
}

.heatmap-split {
  display: grid;
  gap: 0.9rem;
}

.heatmap-block-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
}

.heatmap-block-head h4 {
  margin: 0;
  color: #0f172a;
  font-size: 0.95rem;
}

.heatmap-block-head span {
  color: #64748b;
  font-size: 0.8rem;
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.82rem;
}

.section-title-group {
  display: inline-flex;
  align-items: center;
  gap: 0.58rem;
  flex-wrap: wrap;
}

.section-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.02rem;
  letter-spacing: -0.01em;
}

.section-head span {
  color: #64748b;
  font-size: 0.78rem;
  line-height: 1.55;
}

.section-badge {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.28rem 0.62rem;
  border: 1px solid rgba(255, 255, 255, 0.74);
  background: linear-gradient(90deg, rgba(219, 234, 254, 0.96) 0%, rgba(224, 231, 255, 0.92) 100%);
  color: #1d4ed8 !important;
  font-size: 0.72rem !important;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.74);
}

.heatmap-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.55rem;
}

.subject-grid {
  display: grid;
  grid-template-columns: repeat(var(--subject-columns, 4), minmax(0, 1fr));
  gap: 0;
  overflow: hidden;
  border: 1px solid rgba(226, 232, 240, 0.7);
  border-radius: 18px;
  background: rgba(248, 250, 252, 0.58);
}

.subject-card {
  padding: 1rem 1.02rem;
  display: grid;
  gap: 0.76rem;
}

.subject-card + .subject-card {
  border-left: 1px solid rgba(226, 232, 240, 0.7);
}

.subject-card-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.7rem;
}

.subject-card-top strong,
.row-main strong {
  color: #0f172a;
  font-size: 0.9rem;
}

.subject-card-top span {
  color: #2563eb;
  font-size: 0.8rem;
  font-weight: 800;
}

.subject-card p,
.row-main p,
.empty-tip {
  margin: 0.28rem 0 0;
  color: #475569;
  line-height: 1.58;
  font-size: 0.82rem;
}

.subject-progress {
  height: 0.35rem;
  border-radius: 999px;
  background: #e5e7eb;
  overflow: hidden;
}

.subject-progress span {
  display: block;
  height: 100%;
  min-width: 0.45rem;
  border-radius: inherit;
  background: linear-gradient(90deg, #60a5fa 0%, #2563eb 100%);
}

.result-list-empty {
  border: 1px solid #e5e7eb;
  border-radius: 24px;
  background: #ffffff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
}

.heatmap-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
}

.legend-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.3rem 0.62rem;
  font-size: 0.74rem;
  font-weight: 700;
}

.legend-chip.correct {
  background: #dcfce7;
  color: #15803d;
}

.legend-chip.wrong {
  background: #fee2e2;
  color: #b91c1c;
}

.legend-chip.unanswered {
  background: #f3f4f6;
  color: #6b7280;
}

.legend-chip.subjective {
  background: #e0f2fe;
  color: #0369a1;
}

.legend-chip.subjective-graded {
  background: #dbeafe;
  color: #1d4ed8;
}

.legend-chip.subjective-pending {
  background: #fef3c7;
  color: #b45309;
}

.legend-chip.subjective-failed {
  background: #fee2e2;
  color: #b91c1c;
}

.heatmap-shell {
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(248, 250, 252, 0.88) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.8),
    0 12px 28px rgba(15, 23, 42, 0.045);
  padding: 1rem 1.02rem;
}

.objective-shell {
  display: grid;
  gap: 0.9rem;
}

.heatmap-grid {
  display: grid;
  grid-template-columns: repeat(10, minmax(0, 1fr));
  gap: 0.34rem;
}

.heatmap-cell {
  aspect-ratio: 1 / 1;
  min-height: 2.18rem;
  border: 0;
  border-radius: 11px;
  display: grid;
  place-items: center;
  padding: 0;
  font-family: inherit;
  font-size: 0.72rem;
  font-weight: 800;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.6);
}

button.heatmap-cell {
  appearance: none;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
}

button.heatmap-cell:hover {
  transform: translateY(-1px);
  filter: saturate(1.08);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.7),
    0 10px 18px rgba(15, 23, 42, 0.08);
}

button.heatmap-cell:focus-visible {
  outline: 2px solid #2563eb;
  outline-offset: 2px;
}

.heatmap-cell.correct {
  background: #dcfce7;
  color: #15803d;
}

.heatmap-cell.wrong {
  background: #fee2e2;
  color: #b91c1c;
}

.heatmap-cell.unanswered {
  background: #f3f4f6;
  color: #6b7280;
}

.heatmap-cell.subjective {
  background: #e0f2fe;
  color: #0369a1;
}

.heatmap-cell.subjective-graded {
  background: #dbeafe;
  color: #1d4ed8;
}

.heatmap-cell.subjective-pending {
  background: #fef3c7;
  color: #b45309;
}

.heatmap-cell.subjective-failed {
  background: #fee2e2;
  color: #b91c1c;
}

.subjective-band {
  border: 1px solid rgba(255, 255, 255, 0.82);
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.9) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 18px 38px rgba(15, 23, 42, 0.05);
  padding: 1.04rem;
  display: grid;
  gap: 0.95rem;
}

.subjective-card {
  border-radius: 20px;
  padding: 1rem 1.04rem;
  display: grid;
  gap: 0.68rem;
  border: 1px solid transparent;
  min-height: 220px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85);
  transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
}

.subjective-archive-card[role="button"] {
  cursor: pointer;
  outline: none;
}

.subjective-archive-card[role="button"]:hover {
  transform: translateY(-2px);
  filter: saturate(1.04);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.85),
    0 16px 28px rgba(15, 23, 42, 0.08);
}

.subjective-archive-card[role="button"]:focus-visible {
  outline: 2px solid #2563eb;
  outline-offset: 3px;
}

.subjective-card-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.7rem;
}

.archive-question-label {
  display: inline-flex;
  align-items: center;
  gap: 0.48rem;
}

.archive-question-pill.heatmap-cell {
  width: 2.25rem;
  min-height: 2.25rem;
  flex: 0 0 auto;
  font-size: 0.76rem;
}

.subjective-card-top small,
.subjective-card-top span {
  font-size: 0.76rem;
  font-weight: 700;
}

.subjective-card strong {
  color: #0f172a;
  font-size: 1.72rem;
  line-height: 1;
}

.subjective-card p {
  margin: 0;
  color: #475569;
  line-height: 1.58;
  font-size: 0.81rem;
}

.subjective-archive-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 1rem;
}

.archive-card-top {
  align-items: center;
}

.archive-subject-badge {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.24rem 0.58rem;
  background: rgba(241, 245, 249, 0.95);
  color: #475569;
  font-size: 0.72rem !important;
  letter-spacing: 0.01em;
}

.archive-score-wrap {
  min-height: 3.2rem;
  display: flex;
  align-items: flex-end;
}

.archive-score-wrap strong {
  font-size: 2.2rem;
  font-weight: 900;
  letter-spacing: -0.05em;
}

.archive-score-wrap.failed strong {
  font-size: 1.35rem;
  letter-spacing: -0.02em;
}

.archive-tag {
  display: inline-flex;
  width: fit-content;
  align-items: center;
  border-radius: 999px;
  padding: 0.32rem 0.7rem;
  font-size: 0.71rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.52);
}

.archive-tag.tone-success {
  background: #dcfce7;
  color: #15803d;
}

.archive-tag.tone-warning {
  background: #fef3c7;
  color: #b45309;
}

.archive-tag.tone-danger {
  background: #fee2e2;
  color: #b91c1c;
}

.archive-tag.tone-info {
  background: #dbeafe;
  color: #1d4ed8;
}

.archive-tag.tone-neutral {
  background: #f1f5f9;
  color: #64748b;
}

.archive-summary {
  min-height: 3.7rem;
  color: #334155;
  max-width: 18rem;
}

.error-text {
  margin: 0.75rem 0 0;
  color: #b91c1c;
  font-size: 0.84rem;
  font-weight: 700;
}

.retry-ocr-btn {
  justify-self: start;
  border: 1px solid rgba(185, 28, 28, 0.34);
  border-radius: 6px;
  background: #ffffff;
  color: #b91c1c;
  cursor: pointer;
  font-size: 0.78rem;
  font-weight: 800;
  padding: 0.45rem 0.7rem;
}

.retry-ocr-btn:disabled {
  cursor: wait;
  opacity: 0.64;
}

.subjective-card.subjective-high {
  background: linear-gradient(180deg, #ecfdf5 0%, #dcfce7 100%);
  border-color: #86efac;
}

.subjective-card.subjective-mid {
  background: linear-gradient(180deg, #fefce8 0%, #fef3c7 100%);
  border-color: #fcd34d;
}

.subjective-card.subjective-low {
  background: linear-gradient(180deg, #fff1f2 0%, #fee2e2 100%);
  border-color: #fda4af;
}

.subjective-card.subjective-processing {
  background: linear-gradient(180deg, #f8fbff 0%, #eef6ff 100%);
  border-color: #60a5fa;
  box-shadow:
    0 0 0 1px rgba(96, 165, 250, 0.24),
    0 0 20px rgba(59, 130, 246, 0.14);
}

.subjective-card.subjective-pending {
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
  border-color: #e2e8f0;
  opacity: 0.55;
  filter: grayscale(0.25);
}

.subjective-card.subjective-failed {
  background: linear-gradient(180deg, #fff7f7 0%, #fee2e2 100%);
  border-color: #fecaca;
}

@keyframes processingStatusPulse {
  0%, 100% {
    transform: scale(0.92);
    opacity: 0.72;
  }
  50% {
    transform: scale(1.08);
    opacity: 1;
  }
}

@keyframes processingHaloPulse {
  0%, 100% {
    transform: scale(0.96);
    opacity: 0.64;
  }
  50% {
    transform: scale(1.04);
    opacity: 1;
  }
}

@keyframes processingCorePulse {
  0% {
    transform: scale(0.4);
    opacity: 0.8;
  }
  80% {
    transform: scale(1.7);
    opacity: 0;
  }
  100% {
    transform: scale(1.7);
    opacity: 0;
  }
}

@keyframes processingLineFloat {
  0%, 100% {
    transform: translateY(0);
    opacity: 0.6;
  }
  50% {
    transform: translateY(-5px);
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .processing-status-dot,
  .processing-orbit-halo.halo-one,
  .processing-core-ping,
  .processing-energy-line {
    animation: none !important;
  }
}

.result-list-empty {
  padding: 0.95rem 1rem;
}

.result-exit-actions {
  margin-top: 3.4rem;
  display: flex;
  justify-content: center;
}

.result-exit-btn {
  border: 1px solid color-mix(in srgb, var(--card-accent) 42%, transparent 58%);
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-illustration-end) 56%, var(--card-illustration-alt) 100%);
  color: #ffffff;
  border-radius: 999px;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 14px 26px color-mix(in srgb, var(--card-accent) 20%, rgba(15, 23, 42, 0.04));
  min-height: 2.8rem;
  padding: 0.84rem 1.7rem;
  font-size: 0.95rem;
  font-weight: 700;
  line-height: 1;
  letter-spacing: 0.01em;
  cursor: pointer;
  transition: background-color 0.2s ease, transform 0.18s ease, box-shadow 0.18s ease;
}

.result-exit-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 14px 24px color-mix(in srgb, var(--card-accent) 20%, rgba(15, 23, 42, 0.04));
}

@media (max-width: 800px) {
  .result-summary-grid {
    grid-template-columns: 1fr;
  }

  .subjective-track-card {
    border-left: 0;
    border-top: 1px solid rgba(226, 232, 240, 0.72);
  }

  .subject-grid {
    grid-template-columns: 1fr 1fr;
  }

  .subject-card + .subject-card {
    border-left: 0;
  }

  .subject-card:nth-child(even) {
    border-left: 1px solid rgba(226, 232, 240, 0.7);
  }

  .subject-card:nth-child(n + 3) {
    border-top: 1px solid rgba(226, 232, 240, 0.7);
  }

  .hero-score-card,
  .result-hero-body {
    grid-template-columns: 1fr;
    justify-items: start;
  }

  .hero-stage-art {
    width: 100%;
    min-height: 132px;
  }

  .processing-hero-card {
    gap: 1.15rem;
  }

  .processing-hero-main {
    gap: 0.92rem;
  }

  .processing-hero-visual {
    width: 100%;
    justify-items: center;
  }

  .processing-visual-wrap {
    grid-template-columns: 1fr;
    justify-items: center;
    gap: 0.9rem;
  }

  .processing-orbit {
    width: 166px;
    height: 166px;
  }

  .processing-orbit-ring {
    width: 132px;
    height: 132px;
  }

  .processing-energy-stack {
    width: 100%;
    justify-items: center;
  }

  .failed-badge-shell {
    width: 156px;
    height: 156px;
  }

  .failed-badge-core {
    width: 132px;
    height: 132px;
  }

  .section-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .track-card-head,
  .track-score-row {
    width: 100%;
  }

  .track-card-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .heatmap-actions {
    justify-content: flex-start;
  }

  .heatmap-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }

  .heatmap-block-head {
    flex-direction: column;
  }
}

@media (max-width: 520px) {
  .subject-grid {
    grid-template-columns: 1fr;
  }

  .subject-card:nth-child(even) {
    border-left: 0;
  }

  .subject-card:nth-child(n + 2) {
    border-top: 1px solid rgba(226, 232, 240, 0.7);
  }

  .subjective-archive-grid {
    grid-template-columns: 1fr;
  }

  .heatmap-grid {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }

  .processing-hero-title {
    max-width: 100%;
    font-size: clamp(1.55rem, 8vw, 2rem);
    white-space: normal;
  }

  .processing-hero-highlight {
    font-size: 0.92rem;
  }

  .processing-hero-description {
    max-width: 100%;
    font-size: 0.88rem;
  }

  .processing-chip-row {
    gap: 0.56rem;
  }

  .processing-chip {
    width: 100%;
    justify-content: space-between;
  }

  .score-ring {
    width: 156px;
    height: 156px;
  }

  .hero-score-value {
    font-size: clamp(2.5rem, 11vw, 3.8rem);
  }

  .hero-status-value {
    font-size: clamp(1.55rem, 8vw, 2.3rem);
  }
}
</style>
