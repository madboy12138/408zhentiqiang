<script setup>
import { computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { buildResultCell } from '../question-types/registry'
import { useExamResultStore } from '../stores/useExamResultStore'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  }
})

const router = useRouter()

const { loading, errorText, result, load } = useExamResultStore()

const overviewCards = computed(() => {
  if (!result.value?.session) return []

  // 顶部概览卡只挑最能指导下一步动作的三项指标，避免结果页一上来信息过载。
  return [
    {
      key: 'score',
      label: '客观题得分',
      value: `${result.value.session.objectiveScore}/${result.value.session.objectiveTotalScore}`,
      description: `${result.value.session.year} 年整卷模拟`
    },
    {
      key: 'accuracy',
      label: '客观题正确率',
      value: `${result.value.summary.objectiveAccuracy}%`,
      description: '自动判分部分的即时结果'
    },
    {
      key: 'subjective',
      label: '主观题待复盘',
      value: `${result.value.summary.subjectivePendingCount}`,
      description: '本轮未自动评分的主观题数量'
    }
  ]
})

const subjectCards = computed(() =>
  (result.value?.subjects || []).map((subject) => ({
    ...subject,
    progress: subject.total ? Math.round((subject.correct / subject.total) * 100) : 0
  }))
)

const resultCells = computed(() => {
  const objectiveSource = result.value?.objectiveItems?.length
    ? result.value.objectiveItems
    : result.value?.wrongItems || []
  const subjectiveSource = result.value?.subjectiveItems || []

  // 结果热力图统一走题型注册表组装，保证主观题和客观题都能映射到同一套格子文案。
  return [...objectiveSource, ...subjectiveSource]
    .map((item) => ({
      ...item,
      ...buildResultCell(item)
    }))
    .sort((left, right) => left.questionId - right.questionId)
})

const wrongObjectiveCount = computed(() =>
  resultCells.value.filter((item) => item.section === 'objective' && item.tone !== 'correct').length
)

const heatmapLegendItems = computed(() => {
  const legendItems = [
    { tone: 'correct', label: '正确' },
    { tone: 'wrong', label: '错误' },
    { tone: 'unanswered', label: '未作答' },
    { tone: 'subjective', label: '主观已作答' }
  ]

  return legendItems.filter((item) => resultCells.value.some((cell) => cell.tone === item.tone))
})

function startReview(scope) {
  if (!result.value?.session?.id) return
  // 通过 query 带上来源页，方便复盘页决定返回路径。
  router.push(`/mock-exam/review/${result.value.session.id}?scope=${encodeURIComponent(scope)}&from=result`)
}

async function loadResult() {
  try {
    await load(props.sessionId)
  } catch {
    // Error state is already exposed through the store.
  }
}

watch(
  () => props.sessionId,
  () => {
    loadResult()
  },
  { immediate: true }
)
</script>

<template>
  <section class="exam-result-view">
    <header class="result-head">
      <div>
        <button type="button" class="back-link" @click="router.push('/mock-exam')">返回模拟考试首页</button>
        <h2>模拟考试结果</h2>
        <p>客观题得分已生成，主观题会保留作答内容供你后续复盘。</p>
      </div>
    </header>

    <div v-if="loading" class="result-state loading">正在生成考试报告...</div>
    <div v-else-if="errorText" class="result-state error">
      <strong>考试报告加载失败</strong>
      <p>{{ errorText }}</p>
      <button type="button" class="retry-btn" @click="loadResult">重新获取</button>
    </div>

    <template v-else-if="result?.session">
      <section class="result-summary-grid">
        <article v-for="card in overviewCards" :key="card.key" class="summary-card">
          <small>{{ card.label }}</small>
          <strong>{{ card.value }}</strong>
          <p>{{ card.description }}</p>
        </article>
      </section>

      <section class="result-panel">
        <div class="section-head">
          <h3>分析表现</h3>
          <span>按考试中的题目归属统计</span>
        </div>
        <div class="subject-grid">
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

      <section class="result-section">
        <div class="section-head">
          <div>
            <h3>全局答题卡热力图</h3>
            <span>用整卷状态分布快速决定下一步进入哪种复盘视图</span>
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
        <div class="heatmap-legend">
          <span v-for="item in heatmapLegendItems" :key="item.tone" class="legend-chip" :class="item.tone">{{ item.label }}</span>
        </div>
        <div v-if="resultCells.length" class="heatmap-shell">
          <div class="heatmap-grid">
            <div
              v-for="item in resultCells"
              :key="item.questionUid"
              class="heatmap-cell"
              :class="item.tone"
              :title="`${item.year} 年第 ${item.questionId} 题 · ${item.description}`"
            >
              <span>{{ item.questionId }}</span>
            </div>
          </div>
        </div>
        <div v-else class="empty-tip result-list-empty">这场考试暂时没有可展示的答题状态。</div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.exam-result-view {
  display: grid;
  gap: 0.95rem;
}

.result-head {
  border: 1px solid #dbe3ee;
  border-radius: 22px;
  padding: 1rem 1.1rem;
  background:
    radial-gradient(circle at top right, rgba(37, 99, 235, 0.1), transparent 32%),
    linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
}

.back-link {
  border: none;
  background: transparent;
  color: #2563eb;
  cursor: pointer;
  padding: 0;
  font-size: 0.82rem;
  font-weight: 700;
}

.result-head h2 {
  margin: 0.2rem 0 0;
  color: #0f172a;
  font-size: 1.2rem;
}

.result-head p {
  margin: 0.35rem 0 0;
  color: #475569;
  font-size: 0.9rem;
  line-height: 1.65;
}

.result-state {
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: #ffffff;
  padding: 1rem 1.1rem;
  color: #334155;
}

.result-state.error {
  border-color: #fecaca;
  background: #fff7f7;
}

.result-state p {
  margin: 0.3rem 0 0;
}

.retry-btn {
  margin-top: 0.8rem;
  border: 1px solid #dbe3ee;
  background: #ffffff;
  border-radius: 999px;
  padding: 0.45rem 0.82rem;
  font-size: 0.8rem;
  font-weight: 700;
  cursor: pointer;
}

.result-summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.9rem;
}

.primary-btn,
.secondary-btn {
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  padding: 0.56rem 0.92rem;
}

.primary-btn {
  border: 1px solid #2563eb;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
}

.secondary-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #334155;
}

.ghost-action-btn {
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  padding: 0.56rem 0.92rem;
  border: 1px solid #dbe3ee;
  background: transparent;
  color: #475569;
}

.ghost-action-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.summary-card {
  border: 1px solid #e5e7eb;
  border-radius: 22px;
  background: #ffffff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06);
  padding: 1.05rem 1.1rem;
  display: grid;
  gap: 0.36rem;
}

.summary-card small {
  color: #64748b;
  font-size: 0.76rem;
  font-weight: 700;
}

.summary-card strong {
  color: #0f172a;
  font-size: 2.35rem;
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.04em;
}

.summary-card p {
  margin: 0;
  color: #475569;
  font-size: 0.82rem;
  line-height: 1.6;
}

.result-panel {
  border: 1px solid #e5e7eb;
  border-radius: 24px;
  background: #ffffff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06);
  padding: 1rem 1.05rem;
  display: grid;
  gap: 0.8rem;
}

.result-section {
  display: grid;
  gap: 0.8rem;
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.75rem;
}

.section-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1rem;
}

.section-head span {
  color: #64748b;
  font-size: 0.8rem;
}

.heatmap-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.55rem;
}

.subject-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0.7rem;
}

.subject-card {
  border: 1px solid #e5e7eb;
  border-radius: 18px;
  background: #ffffff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  padding: 0.95rem 1rem;
  display: grid;
  gap: 0.7rem;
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
  font-size: 0.92rem;
}

.subject-card-top span {
  color: #2563eb;
  font-size: 0.84rem;
  font-weight: 800;
}

.subject-card p,
.row-main p,
.empty-tip {
  margin: 0.28rem 0 0;
  color: #475569;
  line-height: 1.6;
  font-size: 0.84rem;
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

.heatmap-shell {
  border: 1px solid #e5e7eb;
  border-radius: 24px;
  background: #ffffff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
  padding: 1rem;
}

.heatmap-grid {
  display: grid;
  grid-template-columns: repeat(10, minmax(0, 1fr));
  gap: 0.55rem;
}

.heatmap-cell {
  aspect-ratio: 1 / 1;
  min-height: 2.55rem;
  border-radius: 12px;
  display: grid;
  place-items: center;
  font-size: 0.78rem;
  font-weight: 800;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.6);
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

.result-list-empty {
  padding: 0.95rem 1rem;
}

@media (max-width: 800px) {
  .result-summary-grid {
    grid-template-columns: 1fr;
  }

  .section-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .heatmap-actions {
    justify-content: flex-start;
  }

  .heatmap-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}

@media (max-width: 520px) {
  .heatmap-grid {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
}
</style>
