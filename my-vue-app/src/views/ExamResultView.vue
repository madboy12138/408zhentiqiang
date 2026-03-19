<script setup>
import { ref, watch } from 'vue'
import { fetchExamSessionResult } from '../services/examApi'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  }
})

const emit = defineEmits(['back', 'start-review'])

const loading = ref(false)
const errorText = ref('')
const result = ref(null)

async function loadResult() {
  if (!props.sessionId) return
  loading.value = true
  errorText.value = ''
  try {
    result.value = await fetchExamSessionResult(props.sessionId)
  } catch (error) {
    errorText.value = error?.message || '加载考试结果失败，请稍后重试'
    result.value = null
  } finally {
    loading.value = false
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
        <button type="button" class="back-link" @click="emit('back')">返回模拟考试首页</button>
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
      <section class="result-actions">
        <button
          v-if="result.summary.reviewableCount > 0"
          type="button"
          class="primary-btn"
          @click="emit('start-review', result.session.id)"
        >
          开始考试复盘
        </button>
        <button type="button" class="secondary-btn" @click="emit('back')">返回模拟考试首页</button>
      </section>

      <section class="result-summary-grid">
        <article class="summary-card primary">
          <small>客观题得分</small>
          <strong>{{ result.session.objectiveScore }}/{{ result.session.objectiveTotalScore }}</strong>
          <p>{{ result.session.year }} 年整卷模拟</p>
        </article>
        <article class="summary-card">
          <small>客观题正确率</small>
          <strong>{{ result.summary.objectiveAccuracy }}%</strong>
          <p>自动判分部分的即时结果</p>
        </article>
        <article class="summary-card">
          <small>主观题待复盘</small>
          <strong>{{ result.summary.subjectivePendingCount }}</strong>
          <p>本轮未自动评分的主观题数量</p>
        </article>
      </section>

      <section class="result-section">
        <div class="section-head">
          <h3>分科表现</h3>
          <span>按考试中的题目归属统计</span>
        </div>
        <div class="subject-grid">
          <article v-for="subject in result.subjects" :key="subject.subject" class="subject-card">
            <strong>{{ subject.label || subject.subject }}</strong>
            <p>答对 {{ subject.correct }} / 已答 {{ subject.submitted }} / 总题 {{ subject.total }}</p>
          </article>
        </div>
      </section>

      <section class="result-section">
        <div class="section-head">
          <h3>客观题错题</h3>
          <span>{{ result.wrongItems.length }} 道</span>
        </div>
        <div v-if="result.wrongItems.length" class="wrong-list">
          <article v-for="item in result.wrongItems" :key="item.questionUid" class="wrong-item">
            <div>
              <strong>{{ item.year }} 年第 {{ item.questionId }} 题</strong>
              <p>{{ item.title || '题目标题待补充' }}</p>
            </div>
            <div class="wrong-answer-meta">
              <span>你的答案：{{ item.selectedOption || '未作答' }}</span>
              <span>正确答案：{{ item.correctAnswer || '待补' }}</span>
            </div>
          </article>
        </div>
        <div v-else class="empty-tip">这场考试的客观题全部答对了，继续保持。</div>
      </section>

      <section class="result-section">
        <div class="section-head">
          <h3>主观题待复盘</h3>
          <span>{{ result.subjectiveItems.length }} 道</span>
        </div>
        <div v-if="result.subjectiveItems.length" class="wrong-list">
          <article v-for="item in result.subjectiveItems" :key="item.questionUid" class="wrong-item subjective-item">
            <div>
              <strong>{{ item.year }} 年第 {{ item.questionId }} 题</strong>
              <p>{{ item.title || '主观题标题待补充' }}</p>
            </div>
            <div class="wrong-answer-meta subjective-meta">
              <span>{{ item.subjectiveAnswer ? '已填写作答' : '未填写作答' }}</span>
            </div>
          </article>
        </div>
        <div v-else class="empty-tip">这场考试没有主观题需要额外复盘。</div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.exam-result-view {
  display: grid;
  gap: 0.95rem;
}

.result-head,
.result-section,
.summary-card {
  border: 1px solid #dbe3ee;
  border-radius: 22px;
  background: #ffffff;
}

.result-head {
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

.result-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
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

.summary-card {
  padding: 1rem 1.05rem;
  display: grid;
  gap: 0.28rem;
}

.summary-card.primary {
  background: linear-gradient(180deg, #eff6ff 0%, #ffffff 100%);
  border-color: #bfdbfe;
}

.summary-card small {
  color: #64748b;
  font-size: 0.76rem;
  font-weight: 700;
}

.summary-card strong {
  color: #0f172a;
  font-size: 1.56rem;
  line-height: 1.05;
}

.summary-card p {
  margin: 0;
  color: #475569;
  font-size: 0.82rem;
  line-height: 1.6;
}

.result-section {
  padding: 1rem 1.05rem;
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

.subject-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0.7rem;
}

.subject-card,
.wrong-item,
.empty-tip {
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #f8fafc;
  padding: 0.85rem 0.9rem;
}

.subject-card strong,
.wrong-item strong {
  color: #0f172a;
  font-size: 0.92rem;
}

.subject-card p,
.wrong-item p,
.empty-tip {
  margin: 0.28rem 0 0;
  color: #475569;
  line-height: 1.6;
  font-size: 0.84rem;
}

.wrong-list {
  display: grid;
  gap: 0.7rem;
}

.wrong-item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
}

.wrong-answer-meta {
  display: grid;
  gap: 0.2rem;
  color: #64748b;
  font-size: 0.78rem;
  text-align: right;
}

.subjective-item {
  align-items: center;
}

.subjective-meta {
  align-self: center;
}

@media (max-width: 800px) {
  .result-summary-grid {
    grid-template-columns: 1fr;
  }

  .wrong-item {
    flex-direction: column;
  }

  .wrong-answer-meta {
    text-align: left;
  }
}
</style>
