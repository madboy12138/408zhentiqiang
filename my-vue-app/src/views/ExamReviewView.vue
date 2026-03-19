<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { fetchExamSessionReview, updateExamReviewItem } from '../services/examApi'
import { addWrongBookItem } from '../services/wrongBookApi'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  }
})

const emit = defineEmits(['back'])

const loading = ref(false)
const errorText = ref('')
const actionErrorText = ref('')
const actionMessage = ref('')
const bulkSaving = ref(false)
const reviewPayload = ref(null)
const selectedQuestionUid = ref('')
const savingStatusByUid = ref({})
const savingWrongBookByUid = ref({})

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()

const summary = computed(() => {
  return (
    reviewPayload.value?.summary || {
      totalReviewItems: 0,
      understoodCount: 0,
      weakCount: 0,
      pendingCount: 0
    }
  )
})

const reviewItems = computed(() => reviewPayload.value?.items || [])

const selectedItem = computed(() => {
  if (!reviewItems.value.length) return null
  return reviewItems.value.find((item) => item.questionUid === selectedQuestionUid.value) || reviewItems.value[0]
})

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

const pendingWrongBookItems = computed(() =>
  reviewItems.value.filter((item) => item.reviewStatus === 'weak' || item.reviewStatus === 'pending')
)

const selectedItemHasReferenceAnswer = computed(() => Boolean(String(selectedItem.value?.referenceAnswer || '').trim()))

function isSavingStatus(questionUid) {
  return Boolean(savingStatusByUid.value[questionUid])
}

function isSavingWrongBook(questionUid) {
  return Boolean(savingWrongBookByUid.value[questionUid])
}

async function loadReview() {
  if (!props.sessionId) return
  loading.value = true
  errorText.value = ''
  actionErrorText.value = ''
  actionMessage.value = ''
  try {
    reviewPayload.value = await fetchExamSessionReview(props.sessionId)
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

async function updateReviewStatus(questionUid, reviewStatus) {
  if (!questionUid || isSavingStatus(questionUid)) return
  savingStatusByUid.value = {
    ...savingStatusByUid.value,
    [questionUid]: true
  }
  actionErrorText.value = ''
  actionMessage.value = ''

  try {
    const payload = await updateExamReviewItem(props.sessionId, questionUid, { reviewStatus })
    const nextItems = reviewItems.value.map((item) =>
      item.questionUid === questionUid ? payload.item : item
    )
    reviewPayload.value = {
      ...(reviewPayload.value || {}),
      summary: payload.summary,
      items: nextItems
    }
    actionMessage.value =
      reviewStatus === 'understood'
        ? '这道题已标记为看懂了'
        : reviewStatus === 'weak'
          ? '这道题已标记为还不会'
          : '这道题已恢复为稍后再看'
  } catch (error) {
    actionErrorText.value = error?.message || '更新复盘状态失败，请稍后重试'
  } finally {
    savingStatusByUid.value = {
      ...savingStatusByUid.value,
      [questionUid]: false
    }
  }
}

async function addSingleToWrongBook(item) {
  if (!item?.questionUid || isSavingWrongBook(item.questionUid)) return
  savingWrongBookByUid.value = {
    ...savingWrongBookByUid.value,
    [item.questionUid]: true
  }
  actionErrorText.value = ''
  actionMessage.value = ''

  try {
    await addWrongBookItem({
      year: item.year,
      questionId: item.questionId,
      questionUid: item.questionUid,
      count: 1
    })
    actionMessage.value = `已将 ${item.year} 年第 ${item.questionId} 题加入错题本`
  } catch (error) {
    actionErrorText.value = error?.message || '加入错题本失败，请稍后重试'
  } finally {
    savingWrongBookByUid.value = {
      ...savingWrongBookByUid.value,
      [item.questionUid]: false
    }
  }
}

async function addWeakItemsToWrongBook() {
  if (!pendingWrongBookItems.value.length || bulkSaving.value) return
  bulkSaving.value = true
  actionErrorText.value = ''
  actionMessage.value = ''
  try {
    for (const item of pendingWrongBookItems.value) {
      await addWrongBookItem({
        year: item.year,
        questionId: item.questionId,
        questionUid: item.questionUid,
        count: 1
      })
    }
    actionMessage.value = `已将 ${pendingWrongBookItems.value.length} 道仍未掌握的题加入错题本`
  } catch (error) {
    actionErrorText.value = error?.message || '批量加入错题本失败，请稍后重试'
  } finally {
    bulkSaving.value = false
  }
}

function selectItem(questionUid) {
  selectedQuestionUid.value = questionUid
  actionErrorText.value = ''
  actionMessage.value = ''
}

onMounted(() => {
  ensureMarkdownRuntime()
})

watch(
  () => props.sessionId,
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
          <span>待复盘 {{ summary.totalReviewItems }}</span>
          <span>已看懂 {{ summary.understoodCount }}</span>
          <span>还不会 {{ summary.weakCount }}</span>
          <span>稍后再看 {{ summary.pendingCount }}</span>
        </div>
      </div>

      <div class="review-toolbar-actions">
        <button
          type="button"
          class="bulk-btn"
          :disabled="bulkSaving || !pendingWrongBookItems.length"
          @click="addWeakItemsToWrongBook"
        >
          {{ bulkSaving ? '正在加入错题本...' : '把仍未掌握的题加入错题本' }}
        </button>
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
      <div v-else-if="actionMessage" class="action-state success">{{ actionMessage }}</div>

      <div v-if="reviewItems.length" class="review-layout">
        <aside class="review-list">
          <button
            v-for="item in reviewItems"
            :key="item.questionUid"
            type="button"
            class="review-list-item"
            :class="{
              active: selectedItem?.questionUid === item.questionUid,
              understood: item.reviewStatus === 'understood',
              weak: item.reviewStatus === 'weak'
            }"
            @click="selectItem(item.questionUid)"
          >
            <div class="review-item-top">
              <div class="review-item-title">
                <strong>{{ item.year }} 年第 {{ item.questionId }} 题</strong>
                <span>{{ item.subjectLabel || item.subject }}</span>
              </div>
              <span class="status-pill">{{ item.reviewStatus === 'understood' ? '看懂了' : item.reviewStatus === 'weak' ? '还不会' : '稍后再看' }}</span>
            </div>
            <p>{{ item.title || `${item.subjectLabel || item.subject} ${item.type === 'subjective' ? '主观题' : '客观题'}` }}</p>
            <div class="review-answer-line">
              <template v-if="item.type === 'subjective'">
                <span>作答状态：{{ item.subjectiveAnswer ? '已作答' : '未作答' }}</span>
                <span>{{ item.subQuestions?.length ? `小问 ${item.subQuestions.length} 个` : '主观题' }}</span>
              </template>
              <template v-else>
                <span>你的答案：{{ item.selectedOption || '未作答' }}</span>
                <span>正确答案：{{ item.correctAnswer || '待补' }}</span>
              </template>
            </div>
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
                  :class="{
                    selected: selectedItem.selectedOption === option.key,
                    correct: selectedItem.correctAnswer === option.key
                  }"
                >
                  <span class="option-key">{{ option.key }}</span>
                  <div class="markdown-content" v-html="renderMarkdown(option.text)"></div>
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
            <div class="status-actions">
              <button
                type="button"
                class="ghost-btn"
                :disabled="isSavingStatus(selectedItem.questionUid)"
                @click="updateReviewStatus(selectedItem.questionUid, 'understood')"
              >
                看懂了
              </button>
              <button
                type="button"
                class="warn-btn"
                :disabled="isSavingStatus(selectedItem.questionUid)"
                @click="updateReviewStatus(selectedItem.questionUid, 'weak')"
              >
                还不会
              </button>
              <button
                type="button"
                class="ghost-btn"
                :disabled="isSavingStatus(selectedItem.questionUid)"
                @click="updateReviewStatus(selectedItem.questionUid, 'pending')"
              >
                稍后再看
              </button>
            </div>

            <button
              type="button"
              class="primary-btn"
              :disabled="isSavingWrongBook(selectedItem.questionUid)"
              @click="addSingleToWrongBook(selectedItem)"
            >
              {{ isSavingWrongBook(selectedItem.questionUid) ? '正在加入错题本...' : '加入错题本' }}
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
  display: grid;
  gap: 0.95rem;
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

.review-toolbar-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.5rem;
}

.bulk-btn,
.retry-btn,
.ghost-btn,
.warn-btn,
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

.bulk-btn:disabled,
.primary-btn:disabled,
.ghost-btn:disabled,
.warn-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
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

.retry-btn,
.ghost-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #334155;
  cursor: pointer;
  padding: 0.5rem 0.84rem;
}

.warn-btn {
  border: 1px solid #f59e0b;
  background: #fff7ed;
  color: #b45309;
  cursor: pointer;
  padding: 0.5rem 0.84rem;
}

.action-state {
  border-radius: 16px;
  padding: 0.72rem 0.86rem;
  font-size: 0.84rem;
  font-weight: 700;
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
  grid-template-columns: minmax(220px, 260px) minmax(0, 1.5fr);
  gap: 1rem;
  min-width: 0;
}

.review-list {
  padding: 0.85rem;
  display: grid;
  gap: 0.7rem;
  align-content: start;
  align-self: start;
  position: sticky;
  top: 0.8rem;
  height: min(700px, max(360px, calc(100dvh - 13.4rem)));
  overflow-y: auto;
  overscroll-behavior: contain;
}

.review-list-item {
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: #f8fafc;
  padding: 0.78rem 0.82rem;
  text-align: left;
  cursor: pointer;
  display: grid;
  gap: 0.35rem;
}

.review-list-item.active {
  border-color: #2563eb;
  background: linear-gradient(180deg, #eff6ff 0%, #ffffff 100%);
}

.review-list-item.understood {
  border-color: #86efac;
}

.review-list-item.weak {
  border-color: #fdba74;
}

.review-item-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.65rem;
}

.review-item-title {
  display: grid;
  gap: 0.12rem;
  min-width: 0;
}

.review-item-top strong {
  color: #0f172a;
  font-size: 0.88rem;
}

.review-item-title span {
  color: #64748b;
  font-size: 0.72rem;
  font-weight: 700;
}

.status-pill {
  border-radius: 999px;
  background: #ffffff;
  border: 1px solid #dbe3ee;
  color: #475569;
  padding: 0.22rem 0.52rem;
  font-size: 0.72rem;
  font-weight: 700;
}

.review-list-item p,
.review-answer-line {
  margin: 0;
  color: #475569;
  font-size: 0.76rem;
  line-height: 1.55;
}

.review-answer-line {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  color: #64748b;
}

.review-workspace {
  display: grid;
  grid-template-rows: auto auto auto auto;
  align-self: start;
  position: static;
  height: auto;
  min-height: 0;
  overflow: visible;
}

.workspace-head {
  padding: 0.95rem 1.1rem 0.82rem;
  border-bottom: 1px solid #edf2f7;
  display: block;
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
  min-height: 0;
}

.analysis-scroll {
  min-height: 180px;
  max-height: clamp(220px, 34vh, 360px);
  padding: 0.82rem 1.02rem 0.68rem;
  overflow-y: auto;
  overscroll-behavior: contain;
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
  background: #f8fafc;
  padding: 0.56rem 0.68rem;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0.58rem;
  align-items: flex-start;
}

.review-option.selected {
  border-color: #fdba74;
}

.review-option.correct {
  border-color: #86efac;
  background: #f0fdf4;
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
  background: #eff6ff;
  color: #1d4ed8;
  display: inline-grid;
  place-items: center;
  font-weight: 800;
  font-size: 0.78rem;
  line-height: 1;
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
  justify-content: space-between;
  gap: 0.85rem;
  background: #ffffff;
  box-shadow: 0 -10px 20px rgba(15, 23, 42, 0.05);
}

.status-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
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
  .review-layout {
    grid-template-columns: 1fr;
    gap: 0.9rem;
  }

  .review-list,
  .review-workspace {
    position: static;
  }

  .review-list {
    display: flex;
    flex-wrap: nowrap;
    align-items: stretch;
    height: auto;
    max-width: 100%;
    overflow-x: auto;
    overflow-y: hidden;
    padding: 0.5rem 0.15rem 0.7rem;
    gap: 0.7rem;
    scroll-snap-type: x proximity;
  }

  .review-list-item {
    flex: 0 0 220px;
    min-height: 118px;
    scroll-snap-align: start;
  }

  .review-option-list.compact {
    grid-template-columns: 1fr;
  }

  .review-answer-line {
    display: none;
  }

  .review-workspace {
    height: auto;
  }

  .workspace-static {
    min-height: 0;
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

  .review-toolbar-actions,
  .status-actions {
    width: 100%;
    justify-content: flex-start;
  }

  .bulk-btn {
    width: 100%;
    justify-content: center;
  }

  .review-list-item {
    flex-basis: 188px;
    min-height: 108px;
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
