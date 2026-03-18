<script setup>
import { computed, ref, watch } from 'vue'
import {
  createExamSession,
  fetchCurrentExamSession,
  fetchExamHistory
} from '../services/examApi'
import ExamResultView from './ExamResultView.vue'
import ExamSessionView from './ExamSessionView.vue'

const props = defineProps({
  years: {
    type: Array,
    required: true
  },
  selectedYear: {
    type: Number,
    required: true
  },
  isLoggedIn: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:selectedYear', 'require-login'])

const loading = ref(false)
const errorText = ref('')
const actionErrorText = ref('')
const creating = ref(false)
const currentSession = ref(null)
const historyItems = ref([])
const activeSessionId = ref(0)
const resultSessionId = ref(0)

const completedHistory = computed(() => historyItems.value.filter((item) => item.status !== 'in_progress').slice(0, 6))

async function loadLandingData() {
  if (!props.isLoggedIn) {
    currentSession.value = null
    historyItems.value = []
    loading.value = false
    errorText.value = ''
    actionErrorText.value = ''
    activeSessionId.value = 0
    resultSessionId.value = 0
    return
  }

  loading.value = true
  errorText.value = ''
  try {
    const [nextCurrentSession, nextHistory] = await Promise.all([fetchCurrentExamSession(), fetchExamHistory()])
    currentSession.value = nextCurrentSession
    historyItems.value = nextHistory
  } catch (error) {
    errorText.value = error?.message || '获取模拟考试数据失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function startExam() {
  if (!props.isLoggedIn) {
    emit('require-login')
    return
  }

  creating.value = true
  actionErrorText.value = ''

  try {
    const payload = await createExamSession({
      year: props.selectedYear,
      durationMinutes: 180
    })
    activeSessionId.value = payload.session?.id || 0
    currentSession.value = payload.session
    await loadLandingData()
  } catch (error) {
    if (error?.status === 409 && Number(error?.sessionId || 0) > 0) {
      activeSessionId.value = Number(error.sessionId)
      await loadLandingData()
    } else {
      actionErrorText.value = error?.message || '开始模拟考试失败，请稍后重试'
    }
  } finally {
    creating.value = false
  }
}

function continueCurrentExam() {
  if (!currentSession.value?.id) return
  activeSessionId.value = currentSession.value.id
}

async function handleSessionSubmitted(payload) {
  activeSessionId.value = 0
  resultSessionId.value = Number(payload?.sessionId || 0)
  await loadLandingData()
}

async function handleBackToLanding() {
  activeSessionId.value = 0
  await loadLandingData()
}

async function handleResultBack() {
  resultSessionId.value = 0
  await loadLandingData()
}

watch(
  () => props.isLoggedIn,
  () => {
    loadLandingData()
  },
  { immediate: true }
)
</script>

<template>
  <section class="mock-exam-view">
    <ExamSessionView
      v-if="activeSessionId > 0"
      :session-id="activeSessionId"
      @back="handleBackToLanding"
      @submitted="handleSessionSubmitted"
    />

    <ExamResultView
      v-else-if="resultSessionId > 0"
      :session-id="resultSessionId"
      @back="handleResultBack"
    />

    <template v-else>
      <header class="mock-exam-hero">
        <div>
          <span class="eyebrow">模拟考试</span>
          <h2>把整卷真题放进正式考试节奏里做一遍</h2>
          <p>这一页只保留考试必需能力：限时、答题卡、自动保存和交卷，不再混入评论、标签或错题操作。</p>
        </div>
        <div class="hero-actions">
          <button
            type="button"
            class="start-btn"
            :disabled="creating || !years.length"
            @click="startExam"
          >
            {{ creating ? '正在创建考试...' : `开始 ${selectedYear} 年模拟` }}
          </button>
          <button
            v-if="currentSession?.id"
            type="button"
            class="resume-btn"
            @click="continueCurrentExam"
          >
            继续未完成考试
          </button>
        </div>
      </header>

      <section v-if="!isLoggedIn" class="mock-login-tip">
        <strong>登录后才能开始模拟考试</strong>
        <p>模拟考试会保存你的剩余时间和答题进度，所以这里需要登录态。</p>
        <button type="button" class="resume-btn" @click="emit('require-login')">立即登录</button>
      </section>

      <section v-else class="mock-exam-layout">
        <article class="mock-card">
          <div class="card-head">
            <h3>选择年份</h3>
            <span>整卷真题模拟</span>
          </div>

          <div class="year-chip-group">
            <button
              v-for="year in years"
              :key="year"
              type="button"
              class="year-chip"
              :class="{ active: year === selectedYear }"
              @click="emit('update:selectedYear', year)"
            >
              {{ year }}
            </button>
          </div>

          <div v-if="actionErrorText" class="inline-error">{{ actionErrorText }}</div>

          <ul class="check-list">
            <li>默认 180 分钟，按该年份全卷题目顺序作答。</li>
            <li>客观题交卷后自动判分，主观题保留作答文本待复盘。</li>
            <li>考试过程自动保存，刷新页面后可继续。</li>
          </ul>
        </article>

        <article class="mock-card">
          <div class="card-head">
            <h3>未完成考试</h3>
            <span v-if="currentSession?.id">可继续</span>
          </div>

          <div v-if="loading" class="card-state">正在检查是否有未完成考试...</div>
          <div v-else-if="errorText" class="card-state error">
            <strong>模拟考试状态获取失败</strong>
            <p>{{ errorText }}</p>
            <button type="button" class="resume-btn" @click="loadLandingData">重新获取</button>
          </div>
          <div v-else-if="currentSession?.id" class="current-session-card">
            <strong>{{ currentSession.year }} 年整卷模拟</strong>
            <p>剩余时间和当前作答进度会在继续进入后同步回来。</p>
            <button type="button" class="resume-btn" @click="continueCurrentExam">继续考试</button>
          </div>
          <div v-else class="card-state">当前没有未完成考试，可以直接开始新一场。</div>
        </article>

        <article class="mock-card history-card">
          <div class="card-head">
            <h3>最近考试记录</h3>
            <span>{{ completedHistory.length }} 场</span>
          </div>

          <div v-if="loading" class="card-state">正在加载历史记录...</div>
          <ul v-else-if="completedHistory.length" class="history-list">
            <li v-for="item in completedHistory" :key="item.id" class="history-item">
              <div>
                <strong>{{ item.year }} 年整卷模拟</strong>
                <p>{{ item.status === 'expired' ? '超时交卷' : '已交卷' }}</p>
              </div>
              <div class="history-score">
                <span>客观题</span>
                <strong>{{ item.objectiveScore }}/{{ item.objectiveTotalScore }}</strong>
              </div>
            </li>
          </ul>
          <div v-else class="card-state">你还没有完整交卷的模拟考试记录。</div>
        </article>
      </section>
    </template>
  </section>
</template>

<style scoped>
.mock-exam-view {
  display: grid;
  gap: 0.95rem;
}

.mock-exam-hero,
.mock-card,
.mock-login-tip {
  border: 1px solid #dbe3ee;
  border-radius: 24px;
  background: #ffffff;
}

.mock-exam-hero {
  padding: 1.1rem 1.2rem;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  background:
    radial-gradient(circle at top left, rgba(14, 165, 233, 0.12), transparent 34%),
    linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.28rem 0.58rem;
  background: #ecfeff;
  color: #0f766e;
  font-size: 0.76rem;
  font-weight: 800;
}

.mock-exam-hero h2 {
  margin: 0.45rem 0 0;
  color: #0f172a;
  font-size: 1.3rem;
}

.mock-exam-hero p {
  margin: 0.38rem 0 0;
  color: #475569;
  font-size: 0.92rem;
  line-height: 1.68;
  max-width: 62ch;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.55rem;
}

.start-btn,
.resume-btn {
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
}

.start-btn {
  border: 1px solid #0f766e;
  background: linear-gradient(180deg, #14b8a6 0%, #0f766e 100%);
  color: #ffffff;
  padding: 0.6rem 0.95rem;
  box-shadow: 0 12px 22px rgba(15, 118, 110, 0.18);
}

.resume-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #0f172a;
  padding: 0.56rem 0.92rem;
}

.start-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  box-shadow: none;
}

.mock-login-tip {
  padding: 1rem 1.1rem;
  display: grid;
  gap: 0.45rem;
  background: linear-gradient(180deg, #fffaf0 0%, #ffffff 100%);
}

.mock-login-tip strong {
  color: #92400e;
}

.mock-login-tip p {
  margin: 0;
  color: #57534e;
  line-height: 1.65;
}

.mock-exam-layout {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.9rem;
}

.mock-card {
  padding: 1rem 1.05rem;
  display: grid;
  align-content: start;
  gap: 0.85rem;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 0.75rem;
}

.card-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1rem;
}

.card-head span {
  color: #64748b;
  font-size: 0.78rem;
}

.year-chip-group {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.year-chip {
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: #ffffff;
  color: #334155;
  padding: 0.45rem 0.78rem;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
}

.year-chip.active {
  border-color: #0f766e;
  background: #ecfeff;
  color: #0f766e;
}

.inline-error,
.card-state.error {
  color: #b91c1c;
}

.check-list,
.history-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.check-list {
  display: grid;
  gap: 0.45rem;
  color: #475569;
  font-size: 0.84rem;
  line-height: 1.65;
}

.check-list li {
  position: relative;
  padding-left: 1rem;
}

.check-list li::before {
  content: '•';
  position: absolute;
  left: 0;
  color: #0f766e;
}

.card-state,
.current-session-card,
.history-item {
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: #f8fafc;
  padding: 0.85rem 0.9rem;
}

.card-state p,
.current-session-card p {
  margin: 0.3rem 0 0;
  color: #475569;
  line-height: 1.6;
}

.current-session-card {
  display: grid;
  gap: 0.7rem;
}

.current-session-card strong,
.history-item strong {
  color: #0f172a;
  font-size: 0.92rem;
}

.history-list {
  display: grid;
  gap: 0.65rem;
}

.history-item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
}

.history-item p {
  margin: 0.26rem 0 0;
  color: #64748b;
  font-size: 0.8rem;
}

.history-score {
  text-align: right;
}

.history-score span {
  display: block;
  color: #64748b;
  font-size: 0.72rem;
}

.history-score strong {
  margin-top: 0.2rem;
  display: block;
}

@media (max-width: 1020px) {
  .mock-exam-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 720px) {
  .mock-exam-hero {
    flex-direction: column;
  }

  .hero-actions {
    width: 100%;
    justify-content: flex-start;
  }
}
</style>
