<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { getSyllabusPointName } from '../data/questionBank/syllabus'
import { fetchExamSessionReview } from '../services/examApi'
import { addWrongBookItem, fetchWrongBook, removeWrongBookItem } from '../services/wrongBookApi'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  },
  scope: {
    type: String,
    default: 'reviewable'
  }
})

const emit = defineEmits(['back', 'wrong-book-updated'])

const loading = ref(false)
const errorText = ref('')
const actionErrorText = ref('')
const reviewPayload = ref(null)
const selectedQuestionUid = ref('')
const savingWrongBookByUid = ref({})
const wrongBookByUid = ref({})

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()

const summary = computed(() => {
  return (
    reviewPayload.value?.summary || {
      totalReviewItems: 0
    }
  )
})

const reviewItems = computed(() => reviewPayload.value?.items || [])
const reviewScopeLabel = computed(() => {
  if (props.scope === 'all') return '全卷解析'
  if (props.scope === 'wrong_only') return '仅错题解析'
  return '待复盘题'
})

const selectedItem = computed(() => {
  if (!reviewItems.value.length) return null
  return reviewItems.value.find((item) => item.questionUid === selectedQuestionUid.value) || reviewItems.value[0]
})

function reviewResultTone(item) {
  if (item?.type === 'choice') {
    if (!item?.selectedOption) return 'unanswered'
    return item.selectedOption === item.correctAnswer ? 'correct' : 'wrong'
  }
  return item?.subjectiveAnswer ? 'correct' : 'unanswered'
}

function reviewPointLine(item) {
  const pointId = Array.isArray(item?.pointIds) ? item.pointIds.find(Boolean) : ''
  return pointId ? getSyllabusPointName(pointId) : '未标注知识点'
}

function reviewSubjectLine(item) {
  return item?.subjectLabel || item?.subject || '未分类'
}

function reviewResultLabel(item) {
  if (item?.type === 'choice') {
    if (!item?.selectedOption) return '未答'
    return item.selectedOption === item.correctAnswer ? '正确' : '错误'
  }
  return item?.subjectiveAnswer ? '已作答' : '未作答'
}

function reviewSecondaryLine(item) {
  const subject = reviewSubjectLine(item)
  const point = reviewPointLine(item)
  if (subject && point && point !== '未标注知识点') return `${subject} · ${point}`
  if (subject) return subject
  if (point) return point
  return '未分类'
}

function stripMarkdownText(value) {
  return String(value || '')
    .replace(/!\[[^\]]*]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)]\([^)]*\)/g, '$1')
    .replace(/[`*_>#~-]/g, ' ')
    .replace(/\$+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function shouldUseCompactOptionLayout(item) {
  const options = Array.isArray(item?.options) ? item.options : []
  if (options.length < 2 || options.length > 4) return false

  return options.every((option) => {
    const raw = String(option?.text || '')
    const plainText = stripMarkdownText(raw)
    if (!plainText) return false
    if (raw.includes('\n') || raw.includes('$$') || raw.includes('```') || raw.includes('<br')) {
      return false
    }
    return plainText.length <= 18
  })
}

const useCompactOptionsLayout = computed(() => shouldUseCompactOptionLayout(selectedItem.value))

const selectedItemHasReferenceAnswer = computed(() => Boolean(String(selectedItem.value?.referenceAnswer || '').trim()))

function optionState(optionKey) {
  if (!selectedItem.value) return 'default'
  if (selectedItem.value.correctAnswer === optionKey) return 'correct'
  if (selectedItem.value.selectedOption === optionKey && selectedItem.value.selectedOption !== selectedItem.value.correctAnswer) return 'wrong'
  return 'default'
}

function optionStateIcon(optionKey) {
  const state = optionState(optionKey)
  if (state === 'correct') return '✓'
  if (state === 'wrong') return '✗'
  return ''
}

function isSavingWrongBook(questionUid) {
  return Boolean(savingWrongBookByUid.value[questionUid])
}

function isInWrongBook(questionUid) {
  return Boolean(questionUid && wrongBookByUid.value[questionUid])
}

function wrongBookButtonLabel(item) {
  if (!item?.questionUid) return '加入错题本'
  if (isSavingWrongBook(item.questionUid)) {
    return isInWrongBook(item.questionUid) ? '正在移出错题本...' : '正在加入错题本...'
  }
  return isInWrongBook(item.questionUid) ? '已加入错题本' : '加入错题本'
}

async function syncWrongBookState() {
  try {
    const items = await fetchWrongBook()
    wrongBookByUid.value = items.reduce((map, item) => {
      if (item?.questionUid) map[item.questionUid] = true
      return map
    }, {})
  } catch {
    wrongBookByUid.value = wrongBookByUid.value || {}
  }
}

async function loadReview() {
  if (!props.sessionId) return
  loading.value = true
  errorText.value = ''
  actionErrorText.value = ''
  try {
    const [reviewResult] = await Promise.all([fetchExamSessionReview(props.sessionId, props.scope), syncWrongBookState()])
    reviewPayload.value = reviewResult
    const nextSelectedUid = selectedQuestionUid.value
    const hasSelected = reviewPayload.value.items.some((item) => item.questionUid === nextSelectedUid)
    selectedQuestionUid.value = hasSelected ? nextSelectedUid : reviewPayload.value.items[0]?.questionUid || ''
  } catch (error) {
    errorText.value = error?.message || '加载考试复盘失败，请稍后重试'
    reviewPayload.value = null
    selectedQuestionUid.value = ''
  } finally {
    loading.value = false
  }
}

async function addSingleToWrongBook(item) {
  if (!item?.questionUid || isSavingWrongBook(item.questionUid)) return
  const wasInWrongBook = isInWrongBook(item.questionUid)
  savingWrongBookByUid.value = {
    ...savingWrongBookByUid.value,
    [item.questionUid]: true
  }
  actionErrorText.value = ''

  try {
    if (wasInWrongBook) {
      await removeWrongBookItem({
        year: item.year,
        questionId: item.questionId,
        questionUid: item.questionUid
      })
      const nextWrongBookByUid = { ...wrongBookByUid.value }
      delete nextWrongBookByUid[item.questionUid]
      wrongBookByUid.value = nextWrongBookByUid
    } else {
      await addWrongBookItem({
        year: item.year,
        questionId: item.questionId,
        questionUid: item.questionUid,
        count: 1
      })
      wrongBookByUid.value = {
        ...wrongBookByUid.value,
        [item.questionUid]: true
      }
    }
    emit('wrong-book-updated', {
      action: wasInWrongBook ? 'removed' : 'added',
      questionUid: item.questionUid,
      year: item.year,
      questionId: item.questionId
    })
  } catch (error) {
    actionErrorText.value = error?.message || (wasInWrongBook ? '取消加入错题本失败，请稍后重试' : '加入错题本失败，请稍后重试')
  } finally {
    savingWrongBookByUid.value = {
      ...savingWrongBookByUid.value,
      [item.questionUid]: false
    }
  }
}

function selectItem(questionUid) {
  selectedQuestionUid.value = questionUid
  actionErrorText.value = ''
}

onMounted(() => {
  ensureMarkdownRuntime()
})

watch(
  () => [props.sessionId, props.scope],
  () => {
    loadReview()
  },
  { immediate: true }
)

watch(
  () => selectedItem.value?.questionUid,
  () => {
    ensureMarkdownRuntime()
  }
)
</script>

<template>
  <section class="exam-review-view">
    <div class="review-toolbar">
      <div class="review-toolbar-main">
        <button type="button" class="back-link" @click="emit('back')">返回考试结果</button>
        <div class="review-toolbar-facts">
          <span>{{ reviewScopeLabel }}</span>
          <span>当前题量 {{ summary.totalReviewItems }}</span>
        </div>
      </div>
    </div>

    <div v-if="loading" class="review-state">正在加载本场考试复盘内容...</div>
    <div v-else-if="errorText" class="review-state error">
      <strong>考试复盘加载失败</strong>
      <p>{{ errorText }}</p>
      <button type="button" class="retry-btn" @click="loadReview">重新获取</button>
    </div>

    <template v-else>
      <div v-if="actionErrorText" class="action-state error">{{ actionErrorText }}</div>

      <div v-if="reviewItems.length" class="review-layout">
        <aside class="review-list">
          <button
            v-for="item in reviewItems"
            :key="item.questionUid"
            type="button"
            class="review-list-item"
            :class="{
              active: selectedItem?.questionUid === item.questionUid
            }"
            @click="selectItem(item.questionUid)"
          >
            <div class="review-item-top">
              <div class="review-item-title-line">
                <span class="result-dot" :class="reviewResultTone(item)"></span>
                <strong>{{ item.year }} 年第 {{ item.questionId }} 题</strong>
              </div>
              <span class="review-item-status" :class="reviewResultTone(item)">{{ reviewResultLabel(item) }}</span>
            </div>
            <p class="review-item-subline">{{ reviewSecondaryLine(item) }}</p>
          </button>
        </aside>

        <section v-if="selectedItem" class="review-workspace">
          <header class="workspace-head">
            <div class="workspace-head-main">
              <span class="question-order">第 {{ selectedItem.questionId }} 题</span>
              <h3>{{ selectedItem.title || '错题复盘区' }}</h3>
              <div class="workspace-meta">
                <span class="meta-chip">{{ selectedItem.subjectLabel || selectedItem.subject }}</span>
                <span class="meta-chip outline">{{ selectedItem.type === 'subjective' ? '主观题' : '选择题' }}</span>
                <span v-if="selectedItem.type === 'subjective'" class="meta-chip answer">
                  作答状态：{{ selectedItem.subjectiveAnswer ? '已作答' : '未作答' }}
                </span>
                <template v-else>
                  <span class="meta-chip answer">你的答案：{{ selectedItem.selectedOption || '未作答' }}</span>
                  <span class="meta-chip correct">正确答案：{{ selectedItem.correctAnswer || '待补' }}</span>
                </template>
              </div>
            </div>
          </header>

          <div class="workspace-static">
            <article class="review-block stem-block">
              <h4>题干</h4>
              <div class="markdown-content" v-html="renderMarkdown(selectedItem.stem)"></div>
            </article>

            <article
              v-if="selectedItem.type === 'subjective' && selectedItem.subQuestions.length"
              class="review-block sub-question-block"
            >
              <h4>小问</h4>
              <div class="sub-question-list">
                <article v-for="item in selectedItem.subQuestions" :key="item.id" class="sub-question-item">
                  <strong>小问 {{ item.id }}</strong>
                  <p>{{ item.stem }}</p>
                </article>
              </div>
            </article>

            <article v-if="selectedItem.options.length" class="review-block options-block">
              <h4>选项</h4>
              <div class="review-option-list" :class="{ compact: useCompactOptionsLayout }">
                <div
                  v-for="option in selectedItem.options"
                  :key="option.key"
                  class="review-option"
                  :class="`option-${optionState(option.key)}`"
                >
                  <div class="review-option-main">
                    <span class="option-key">{{ option.key }}</span>
                    <div class="markdown-content option-copy" v-html="renderMarkdown(option.text)"></div>
                  </div>
                  <span
                    v-if="optionStateIcon(option.key)"
                    class="option-state-icon"
                    :class="`state-${optionState(option.key)}`"
                    aria-hidden="true"
                  >
                    {{ optionStateIcon(option.key) }}
                  </span>
                </div>
              </div>
            </article>

            <article v-if="selectedItem.type === 'subjective'" class="review-block subjective-answer-block">
              <h4>你的作答</h4>
              <p v-if="selectedItem.subjectiveAnswer" class="subjective-answer-text">{{ selectedItem.subjectiveAnswer }}</p>
              <p v-else class="subjective-empty-tip">这道主观题在考试中还没有填写作答内容。</p>
            </article>

            <article
              v-if="selectedItem.type === 'subjective' && selectedItemHasReferenceAnswer"
              class="review-block reference-answer-block"
            >
              <h4>参考答案</h4>
              <div class="markdown-content" v-html="renderMarkdown(selectedItem.referenceAnswer)"></div>
            </article>
          </div>

          <div class="analysis-scroll">
            <article class="review-block analysis-block">
              <h4>解析</h4>
              <div class="markdown-content" v-html="renderMarkdown(selectedItem.analysis || '这道题暂时还没有补充解析。')"></div>
            </article>
          </div>

          <footer class="workspace-actions">
            <button
              type="button"
              class="primary-btn"
              :class="{ 'is-added': isInWrongBook(selectedItem.questionUid) }"
              :disabled="isSavingWrongBook(selectedItem.questionUid)"
              :title="isInWrongBook(selectedItem.questionUid) ? '再次点击可移出错题本' : '加入错题本'"
              @click="addSingleToWrongBook(selectedItem)"
            >
              {{ wrongBookButtonLabel(selectedItem) }}
            </button>
          </footer>
        </section>
      </div>

      <div v-else class="review-empty">
        <strong>这场考试暂时没有需要复盘的题目</strong>
        <p>这次状态不错，可以直接返回结果页查看成绩，或者继续下一场模拟。</p>
      </div>
    </template>
  </section>
</template>

<style scoped>
.exam-review-view {
  display: flex;
  flex-direction: column;
  gap: 0.95rem;
  min-height: 0;
  height: calc(100dvh - 7.5rem);
  overflow: hidden;
}

.review-toolbar,
.review-list,
.review-workspace,
.review-state,
.review-empty {
  border: 1px solid #dbe3ee;
  border-radius: 22px;
  background: #ffffff;
}

.review-toolbar {
  padding: 0.72rem 0.9rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  background: #ffffff;
  flex-shrink: 0;
}

.review-toolbar-main {
  display: flex;
  align-items: center;
  gap: 0.72rem;
  min-width: 0;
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

.review-toolbar-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.review-toolbar-facts span {
  border-radius: 999px;
  border: 1px solid #e8eef7;
  background: #f8fafc;
  padding: 0.26rem 0.56rem;
  color: #475569;
  font-size: 0.74rem;
  font-weight: 700;
}

.retry-btn,
.primary-btn {
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
  border: 1px solid #2563eb;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  cursor: pointer;
  padding: 0.56rem 0.9rem;
}

.primary-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.primary-btn.is-added {
  border-color: #bbf7d0;
  background: #f0fdf4;
  color: #15803d;
  box-shadow: none;
}

.primary-btn.is-added:not(:disabled):hover {
  border-color: #86efac;
  background: #dcfce7;
}

.review-state,
.review-empty {
  padding: 1rem 1.1rem;
  color: #334155;
}

.review-state.error {
  border-color: #fecaca;
  background: #fff7f7;
}

.review-state p,
.review-empty p {
  margin: 0.3rem 0 0;
  line-height: 1.65;
  color: #475569;
}

.retry-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #334155;
  cursor: pointer;
  padding: 0.5rem 0.84rem;
}

.action-state {
  border-radius: 16px;
  padding: 0.72rem 0.86rem;
  font-size: 0.84rem;
  font-weight: 700;
  flex-shrink: 0;
}

.action-state.error {
  border: 1px solid #fecaca;
  background: #fff1f2;
  color: #b91c1c;
}

.action-state.success {
  border: 1px solid #bbf7d0;
  background: #f0fdf4;
  color: #15803d;
}

.review-layout {
  display: grid;
  grid-template-columns: minmax(280px, 336px) minmax(0, 1.45fr);
  gap: 1.08rem;
  min-width: 0;
  min-height: 500px;
  flex: 1 1 0;
  align-items: stretch;
  overflow: hidden;
}

.review-list {
  padding: 0.5rem;
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-content: start;
  align-self: stretch;
  height: 100%;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.review-list-item {
  --review-item-pad-y: 20px;
  --review-item-pad-x: 22px;
  --review-item-top-height: 18px;
  position: relative;
  border: 1px solid transparent !important;
  outline: none !important;
  box-shadow: none !important;
  border-radius: 8px;
  background: transparent;
  padding: var(--review-item-pad-y) var(--review-item-pad-x);
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-height: 0;
  transition: background-color 0.2s ease, color 0.2s ease;
}

.review-list-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: calc(var(--review-item-pad-y) + (var(--review-item-top-height) / 2));
  transform: translateY(-50%);
  height: 16px;
  width: 3px;
  border-radius: 0 4px 4px 0;
  background: transparent;
  transition: background 0.2s;
}

.review-list-item:hover {
  background: #f3f4f6;
}

.review-list-item.active {
  background: #eff6ff;
}

.review-list-item.active::before {
  background: #3b82f6;
}

.review-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 15px;
  width: 100%;
  min-height: var(--review-item-top-height);
}

.review-item-title-line {
  display: inline-flex;
  align-items: center;
  gap: 15px;
  min-width: 0;
  flex: 1;
}

.result-dot {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 999px;
  flex: 0 0 auto;
  background: #cbd5e1;
}

.result-dot.correct {
  background: #16a34a;
}

.result-dot.wrong {
  background: #dc2626;
}

.result-dot.unanswered {
  background: #94a3b8;
}

.review-item-title-line strong {
  color: #374151;
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.review-list-item.active .review-item-title-line strong {
  color: #1d4ed8;
}

.review-item-status {
  flex: 0 0 auto;
  color: #9ca3af;
  font-size: 0.75rem;
  font-weight: 500;
  line-height: 1;
}

.review-item-status.correct {
  color: #059669;
}

.review-item-status.wrong {
  color: #dc2626;
}

.review-item-status.unanswered {
  color: #94a3b8;
}

.review-item-subline {
  margin: 0;
  color: #6b7280;
  font-size: 0.75rem;
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.review-list-item.active .review-item-subline {
  color: #4b5563;
}

.review-workspace {
  display: flex;
  flex-direction: column;
  align-self: stretch;
  position: relative;
  height: 100%;
  min-width: 0;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  background: #ffffff;
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.45) transparent;
}

.workspace-head {
  padding: 0.95rem 1.1rem 0.82rem;
  border-bottom: 1px solid #edf2f7;
  display: block;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  z-index: 20;
  background: #ffffff;
}

.workspace-head-main {
  display: grid;
  gap: 0.52rem;
  min-width: 0;
}

.question-order {
  display: inline-flex;
  align-items: center;
  padding: 0.28rem 0.58rem;
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 0.76rem;
  font-weight: 700;
}

.workspace-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.06rem;
  line-height: 1.45;
}

.workspace-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.34rem 0.62rem;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 0.74rem;
  font-weight: 700;
}

.meta-chip.answer {
  background: #fff7ed;
  color: #b45309;
}

.meta-chip.correct {
  background: #ecfdf5;
  color: #047857;
}

.meta-chip.outline {
  background: #ffffff;
  border: 1px solid #dbe3ee;
  color: #475569;
}

.workspace-static {
  display: grid;
  gap: 0.68rem;
  padding: 0.82rem 1.02rem 0.68rem;
  border-bottom: 1px solid #edf2f7;
  align-content: start;
  flex: 0 0 auto;
  max-height: none;
  overflow: visible;
}

.analysis-scroll {
  flex: 1 0 auto;
  padding: 0.82rem 1.02rem 0.68rem;
  overflow: visible;
}

.review-workspace::-webkit-scrollbar,
.review-list::-webkit-scrollbar {
  width: 7px;
  height: 7px;
}

.review-workspace::-webkit-scrollbar-track,
.review-list::-webkit-scrollbar-track {
  background: transparent;
}

.review-workspace::-webkit-scrollbar-thumb,
.review-list::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.4);
}

.review-block {
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: #ffffff;
  padding: 0.84rem 0.92rem;
  height: auto;
  min-height: 0;
}

.review-block h4 {
  margin: 0 0 0.58rem;
  color: #0f172a;
  font-size: 0.96rem;
}

.stem-block {
  max-height: none;
  overflow: visible;
}

.options-block {
  padding: 0.74rem 0.82rem;
  overflow: visible;
}

.review-option-list {
  display: grid;
  gap: 0.48rem;
}

.review-option-list.compact {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.42rem;
}

.review-option {
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #ffffff;
  padding: 0.68rem 0.9rem;
  display: flex;
  align-items: flex-start;
  gap: 0.72rem;
  transition: border-color 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease;
}

.review-option-main {
  min-width: 0;
  flex: 1 1 auto;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0.62rem;
  align-items: flex-start;
}

.review-option.option-default:hover {
  border-color: #93c5fd;
  box-shadow: 0 8px 18px rgba(37, 99, 235, 0.08);
}

.review-option.option-correct {
  border-color: #86efac;
  background: #f0fdf4;
}

.review-option.option-wrong {
  border-color: #fca5a5;
  background: #fef2f2;
}

.option-state-icon {
  margin-left: auto;
  font-size: 1rem;
  font-weight: 900;
  line-height: 1;
  flex: 0 0 auto;
  align-self: center;
}

.option-state-icon.state-correct {
  color: #16a34a;
}

.option-state-icon.state-wrong {
  color: #dc2626;
}

.sub-question-list {
  display: grid;
  gap: 0.55rem;
}

.sub-question-item {
  border: 1px solid #dbe3ee;
  border-radius: 14px;
  background: #f8fafc;
  padding: 0.72rem 0.78rem;
}

.sub-question-item strong {
  color: #0f172a;
  font-size: 0.88rem;
}

.sub-question-item p,
.subjective-answer-text,
.subjective-empty-tip {
  margin: 0.35rem 0 0;
  color: #475569;
  line-height: 1.72;
  white-space: pre-wrap;
  word-break: break-word;
}

.subjective-empty-tip {
  color: #64748b;
}

.option-key {
  width: 1.68rem;
  height: 1.68rem;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  display: inline-grid;
  place-items: center;
  font-weight: 800;
  font-size: 0.78rem;
  line-height: 1;
}

.review-option.option-correct .option-key {
  background: #dcfce7;
  color: #15803d;
}

.review-option.option-wrong .option-key {
  background: #fee2e2;
  color: #b91c1c;
}

.option-copy {
  min-width: 0;
}

.analysis-block {
  min-height: 100%;
}

.stem-block .markdown-content :deep(img) {
  max-height: min(180px, 22vh);
  width: auto;
  object-fit: contain;
}

.workspace-actions {
  border-top: 1px solid #edf2f7;
  padding: 0.8rem 1.1rem calc(0.86rem + env(safe-area-inset-bottom, 0px));
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.85rem;
  background: #ffffff;
  box-shadow: 0 -10px 20px rgba(15, 23, 42, 0.05);
  flex-shrink: 0;
  margin-top: auto;
  position: sticky;
  bottom: 0;
  z-index: 20;
}

.markdown-content :deep(p) {
  margin: 0.28rem 0;
  color: #334155;
  font-size: 0.94rem;
  line-height: 1.82;
}

.review-option .markdown-content :deep(p) {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.58;
}

.review-option .markdown-content :deep(p + p) {
  margin-top: 0.16rem;
}

.markdown-content :deep(pre) {
  margin: 0.55rem 0;
  padding: 0.8rem 0.9rem;
  border-radius: 14px;
  border: 1px solid #dbe3ee;
  background: #f8fbff;
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: 14px;
}

@media (max-width: 1100px) {
  .exam-review-view {
    height: auto;
    min-height: 0;
    overflow: visible;
  }

  .review-layout {
    grid-template-columns: 1fr;
    gap: 0.9rem;
    min-height: 0;
    height: auto;
    overflow: visible;
  }

  .review-list,
  .review-workspace {
    position: static;
    height: auto;
  }

  .review-list {
    display: flex;
    flex-wrap: nowrap;
    align-items: stretch;
    max-width: 100%;
    overflow-x: auto;
    overflow-y: hidden;
    padding: 0.35rem 0.1rem 0.55rem;
    gap: 0.4rem;
    scroll-snap-type: x proximity;
  }

  .review-list-item {
    flex: 0 0 224px;
    min-height: 88px;
    scroll-snap-align: start;
  }

  .review-option-list.compact {
    grid-template-columns: 1fr;
  }

  .review-workspace {
    height: auto;
    overflow: visible;
  }

  .workspace-static {
    min-height: 0;
    max-height: none;
    overflow: visible;
  }

  .analysis-scroll {
    flex: initial;
    max-height: none;
    overflow: visible;
  }

  .workspace-actions {
    margin-top: 0;
  }
}

@media (max-width: 720px) {
  .review-toolbar,
  .workspace-actions {
    flex-direction: column;
    align-items: flex-start;
  }

  .review-toolbar {
    padding: 0.82rem 0.96rem;
  }

  .review-toolbar-main {
    width: 100%;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.6rem;
  }

  .review-list-item {
    flex-basis: 210px;
    min-height: 86px;
  }

  .workspace-head,
  .workspace-actions {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .workspace-static,
  .analysis-scroll {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .workspace-meta {
    gap: 0.4rem;
  }

  .meta-chip {
    font-size: 0.72rem;
  }

  .workspace-actions {
    gap: 0.7rem;
  }

  .primary-btn {
    width: 100%;
    justify-content: center;
  }
}
</style>
