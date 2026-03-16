<script setup>
import { computed } from 'vue'
import AnimatedNumber from './AnimatedNumber.vue'

const props = defineProps({
  loading: {
    type: Boolean,
    default: false
  },
  stats: {
    type: Object,
    default: null
  }
})

function formatPercent(value) {
  const normalized = Number(value || 0)
  if (!Number.isFinite(normalized)) return '0'
  return Number.isInteger(normalized) ? String(normalized) : normalized.toFixed(1)
}

const overview = computed(() => props.stats?.overview || null)
const subjectItems = computed(() => {
  const items = Array.isArray(props.stats?.subjects) ? props.stats.subjects : []
  return items.filter((item) => Number(item?.totalQuestions || 0) > 0)
})

const activeSubject = computed(() => {
  const list = [...subjectItems.value]
    .filter((item) => Number(item?.submittedQuestions || 0) > 0)
    .sort((a, b) => {
      const submittedDiff = Number(b?.submittedQuestions || 0) - Number(a?.submittedQuestions || 0)
      if (submittedDiff !== 0) return submittedDiff
      return Number(b?.coverageRate || 0) - Number(a?.coverageRate || 0)
    })
  return list[0] || null
})

const weakestSubject = computed(() => {
  const list = [...subjectItems.value]
    .filter((item) => Number(item?.submittedQuestions || 0) > 0)
    .sort((a, b) => {
      const errorDiff = Number(b?.objectiveErrorRate || 0) - Number(a?.objectiveErrorRate || 0)
      if (errorDiff !== 0) return errorDiff
      const wrongBookDiff = Number(b?.wrongCollected || 0) - Number(a?.wrongCollected || 0)
      if (wrongBookDiff !== 0) return wrongBookDiff
      return Number(b?.submittedQuestions || 0) - Number(a?.submittedQuestions || 0)
    })
  return list[0] || null
})

const strongestSubject = computed(() => {
  const list = [...subjectItems.value]
    .filter((item) => Number(item?.objectiveSubmittedQuestions || 0) > 0)
    .sort((a, b) => {
      const accuracyDiff = Number(b?.objectiveAccuracy || 0) - Number(a?.objectiveAccuracy || 0)
      if (accuracyDiff !== 0) return accuracyDiff
      return Number(b?.submittedQuestions || 0) - Number(a?.submittedQuestions || 0)
    })
  return list[0] || null
})
</script>

<template>
  <section class="learning-stats">
    <div class="panel-head">
      <div>
        <h2>累计学习概览</h2>
        <p>这里看跨年份的整体进度；下方年份区继续专注当前这套题的完成情况。</p>
      </div>
      <span class="head-badge">登录态</span>
    </div>

    <div v-if="loading" class="panel-placeholder">
      正在汇总你的累计做题数据...
    </div>

    <div v-else-if="overview" class="panel-body">
      <div class="overview-grid">
        <article class="overview-card tone-coverage">
          <span class="label">累计覆盖</span>
          <strong><AnimatedNumber :value="Number(overview.submittedQuestions || 0)" /> / <AnimatedNumber :value="Number(overview.totalQuestions || 0)" /></strong>
          <p>{{ formatPercent(overview.coverageRate) }}% 的题目已有作答记录</p>
        </article>

        <article class="overview-card tone-accuracy">
          <span class="label">客观题正确率</span>
          <strong>{{ formatPercent(overview.objectiveAccuracy) }}%</strong>
          <p>最新结果：答对 <AnimatedNumber :value="Number(overview.correctQuestions || 0)" /> 题</p>
        </article>

        <article class="overview-card tone-subjective">
          <span class="label">主观题提交</span>
          <strong><AnimatedNumber :value="Number(overview.subjectiveSubmittedQuestions || 0)" /></strong>
          <p>已提交需要复盘的主观题答案</p>
        </article>

        <article class="overview-card tone-wrong-book">
          <span class="label">错题本</span>
          <strong><AnimatedNumber :value="Number(overview.wrongCollected || 0)" /></strong>
          <p>已收录的重点回刷题目</p>
        </article>
      </div>

      <div class="focus-grid">
        <article class="focus-card">
          <span class="focus-label">最常练科目</span>
          <template v-if="activeSubject">
            <strong>{{ activeSubject.label }}</strong>
            <p>累计已提交 <AnimatedNumber :value="Number(activeSubject.submittedQuestions || 0)" /> 题，覆盖 {{ formatPercent(activeSubject.coverageRate) }}%</p>
          </template>
          <p v-else>还没有形成稳定练习轨迹。</p>
        </article>

        <article class="focus-card">
          <span class="focus-label">当前短板</span>
          <template v-if="weakestSubject">
            <strong>{{ weakestSubject.label }}</strong>
            <p>客观题错误率 {{ formatPercent(weakestSubject.objectiveErrorRate) }}%，错题本 <AnimatedNumber :value="Number(weakestSubject.wrongCollected || 0)" /> 题</p>
          </template>
          <p v-else>先完成几道题，我们再帮你识别短板。</p>
        </article>

        <article class="focus-card">
          <span class="focus-label">当前最稳</span>
          <template v-if="strongestSubject">
            <strong>{{ strongestSubject.label }}</strong>
            <p>客观题正确率 {{ formatPercent(strongestSubject.objectiveAccuracy) }}%，累计提交 <AnimatedNumber :value="Number(strongestSubject.submittedQuestions || 0)" /> 题</p>
          </template>
          <p v-else>暂时还没有可比较的客观题成绩。</p>
        </article>
      </div>
    </div>

    <div v-else class="panel-placeholder">
      暂无可展示的累计统计，先做几道题我们再来汇总。
    </div>
  </section>
</template>

<style scoped>
.learning-stats {
  margin-top: 1rem;
  padding: 1rem;
  border-radius: 18px;
  border: 1px solid #d8e4ef;
  background:
    radial-gradient(circle at top right, rgba(14, 165, 233, 0.12), transparent 30%),
    linear-gradient(135deg, #ffffff 0%, #f8fbff 100%);
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.panel-head h2 {
  margin: 0;
  font-size: 1.12rem;
  color: #0f172a;
}

.panel-head p {
  margin: 0.3rem 0 0;
  font-size: 0.85rem;
  color: #64748b;
}

.head-badge {
  display: inline-flex;
  align-items: center;
  padding: 0.25rem 0.62rem;
  border-radius: 999px;
  background: #dbeafe;
  color: #1d4ed8;
  font-size: 0.76rem;
  font-weight: 600;
}

.panel-placeholder {
  margin-top: 0.9rem;
  padding: 0.9rem 1rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.82);
  color: #64748b;
  font-size: 0.9rem;
}

.panel-body {
  margin-top: 0.9rem;
}

.overview-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.75rem;
}

.overview-card {
  padding: 0.9rem;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.16);
}

.overview-card .label {
  display: block;
  font-size: 0.8rem;
  color: #475569;
}

.overview-card strong {
  display: block;
  margin-top: 0.3rem;
  font-size: 1.42rem;
  color: #0f172a;
}

.overview-card p {
  margin: 0.36rem 0 0;
  font-size: 0.8rem;
  color: #64748b;
}

.tone-coverage {
  background: linear-gradient(135deg, rgba(219, 234, 254, 0.78), rgba(240, 249, 255, 0.95));
}

.tone-accuracy {
  background: linear-gradient(135deg, rgba(220, 252, 231, 0.82), rgba(240, 253, 244, 0.95));
}

.tone-subjective {
  background: linear-gradient(135deg, rgba(237, 233, 254, 0.82), rgba(250, 245, 255, 0.95));
}

.tone-wrong-book {
  background: linear-gradient(135deg, rgba(255, 237, 213, 0.82), rgba(255, 247, 237, 0.95));
}

.focus-grid {
  margin-top: 0.8rem;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.65rem;
}

.focus-card {
  padding: 0.82rem 0.9rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.88);
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.16);
}

.focus-label {
  display: block;
  font-size: 0.78rem;
  color: #64748b;
}

.focus-card strong {
  display: block;
  margin-top: 0.24rem;
  font-size: 1.04rem;
  color: #0f172a;
}

.focus-card p {
  margin: 0.36rem 0 0;
  font-size: 0.82rem;
  color: #64748b;
}

@media (max-width: 900px) {
  .overview-grid,
  .focus-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .panel-head {
    flex-direction: column;
  }

  .overview-grid,
  .focus-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
