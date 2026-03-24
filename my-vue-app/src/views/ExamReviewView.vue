<script setup>
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useExamReviewWrongBook } from '../composables/useExamReviewWrongBook'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import {
  buildReviewViewModel,
  getQuestionReviewComponent,
  getQuestionTypeLabel
} from '../question-types/registry'
import { useExamReviewStore } from '../stores/useExamReviewStore'
import { useWrongBookStore } from '../stores/useWrongBookStore'
import ChoiceReviewPanel from '../components/review/ChoiceReviewPanel.vue'
import SubjectiveReviewPanel from '../components/review/SubjectiveReviewPanel.vue'
import {
  optionState as resolveOptionState,
  optionStateIcon as resolveOptionStateIcon,
  reviewResultLabel,
  reviewResultTone,
  reviewSecondaryLine,
  shouldUseCompactOptionLayout
} from '../utils/examReviewPresentation'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  },
  scope: {
    type: String,
    default: 'reviewable'
  },
  backLabel: {
    type: String,
    default: '返回考试结果'
  }
})

const emit = defineEmits(['back', 'wrong-book-updated'])

const route = useRoute()
const router = useRouter()
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const reviewStore = useExamReviewStore()
const wrongBookStore = useWrongBookStore()
const reviewComponentMap = {
  ChoiceReviewPanel,
  SubjectiveReviewPanel
}

const {
  actionErrorText,
  clearActionError,
  isSavingWrongBook,
  isInWrongBook,
  wrongBookButtonLabel,
  syncWrongBookState,
  addSingleToWrongBook
} = useExamReviewWrongBook({
  wrongBookStore,
  onUpdated(payload) {
    emit('wrong-book-updated', payload)
  }
})

const { loading, errorText, summary, reviewItems, selectedItem } = reviewStore

const reviewScopeLabel = computed(() => {
  if (props.scope === 'all') return '全卷解析'
  if (props.scope === 'wrong_only') return '仅错题解析'
  return '待复盘题'
})

const useCompactOptionsLayout = computed(() => shouldUseCompactOptionLayout(selectedItem.value))
const selectedItemTypeLabel = computed(() => getQuestionTypeLabel(selectedItem.value?.type))
const selectedItemReviewModel = computed(() => buildReviewViewModel(selectedItem.value || {}))
const selectedItemReviewSections = computed(() => selectedItemReviewModel.value?.contentSections || [])
const selectedItemReviewComponent = computed(() => {
  return reviewComponentMap[getQuestionReviewComponent(selectedItem.value?.type)] || SubjectiveReviewPanel
})
const selectedItemReviewComponentProps = computed(() => {
  if (!selectedItem.value) return {}

  // 题型差异在这里被压平成组件 props，模板层不用再写一大段条件分支。
  if (selectedItemReviewComponent.value === ChoiceReviewPanel) {
    return {
      item: selectedItem.value,
      compact: useCompactOptionsLayout.value,
      renderMarkdown,
      optionState,
      optionStateIcon
    }
  }

  return {
    sections: selectedItemReviewSections.value,
    renderMarkdown
  }
})

function optionState(optionKey) {
  return resolveOptionState(selectedItem.value, optionKey)
}

function optionStateIcon(optionKey) {
  return resolveOptionStateIcon(selectedItem.value, optionKey)
}

async function loadReviewWorkspace() {
  clearActionError()
  try {
    await reviewStore.load({
      sessionId: props.sessionId,
      scope: props.scope,
      onLoad: syncWrongBookState
    })
  } catch {
    // Error state is already exposed through the review store.
  }
}

function handleSelectItem(questionUid) {
  reviewStore.selectItem(questionUid)
  clearActionError()
}

function handleBack() {
  // 从结果页进入复盘时返回结果页；直接进入复盘页时则回模考首页。
  if (String(route.query.from || 'landing') === 'result') {
    router.push(`/mock-exam/result/${props.sessionId}`)
    return
  }
  router.push('/mock-exam')
}

onMounted(() => {
  ensureMarkdownRuntime()
})

onBeforeUnmount(() => {
  reviewStore.reset()
  clearActionError()
})

watch(
  () => [props.sessionId, props.scope],
  () => {
    loadReviewWorkspace()
  },
  { immediate: true }
)

watch(
  () => selectedItem.value?.questionUid,
  () => {
    // 不同题目可能首次出现公式/表格，切题时补一次 markdown 运行时预热更稳妥。
    ensureMarkdownRuntime()
  }
)
</script>

<template>
  <section class="exam-review-view">
    <div class="review-toolbar">
      <div class="review-toolbar-main">
        <button type="button" class="back-link" @click="handleBack">{{ backLabel }}</button>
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
      <button type="button" class="retry-btn" @click="loadReviewWorkspace">重新获取</button>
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
            @click="handleSelectItem(item.questionUid)"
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
                <span class="meta-chip outline">{{ selectedItemTypeLabel }}</span>
                <span class="meta-chip answer">
                  {{ selectedItemReviewModel.answerSummaryLabel }}：{{ selectedItemReviewModel.answerSummaryValue }}
                </span>
                <span
                  v-for="chip in selectedItemReviewModel.headerChips || []"
                  :key="chip.key"
                  class="meta-chip"
                  :class="chip.tone || 'outline'"
                >
                  {{ chip.text }}
                </span>
              </div>
            </div>
          </header>

          <div class="workspace-static">
            <article class="review-block stem-block">
              <h4>题干</h4>
              <div class="markdown-content" v-html="renderMarkdown(selectedItem.stem)"></div>
            </article>

            <component :is="selectedItemReviewComponent" v-bind="selectedItemReviewComponentProps" />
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
