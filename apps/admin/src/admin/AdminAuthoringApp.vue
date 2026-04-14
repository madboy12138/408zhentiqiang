<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthoringEditorPanel from './components/authoring/AuthoringEditorPanel.vue'
import AuthoringPreviewPanel from './components/authoring/AuthoringPreviewPanel.vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { useAdminAuthoringStore } from '../stores/admin/useAdminAuthoringStore'

const route = useRoute()
const router = useRouter()
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const focusSection = ref('')
const {
  MAX_CHOICE_OPTIONS,
  examOptions,
  activeExamCode,
  hasSelectedExam,
  hasDraftExam,
  form,
  filters,
  items,
  options,
  subQuestionText,
  loadingList,
  loadingExisting,
  loadingAction,
  errorText,
  successText,
  copySuccess,
  generatingRubric,
  gradingRubricDebug,
  gradingRubricReviewWarnings,
  gradingRubricWarnings,
  previewQuestion,
  previewDirty,
  readinessSummary,
  canPublish,
  publishStatusText,
  publishDisabledReason,
  previewActionLabel,
  previewActionDisabled,
  heroMetrics,
  markdownOutput,
  pointIds,
  pointSuggestions,
  selectedPointEntries,
  pointSearchQuery,
  filteredPointSuggestions,
  availableAnswerKeys,
  isChoice,
  searchSectionOptions,
  sectionOptions,
  questionTypeOptions,
  answerTypeOptions,
  identityLocked,
  selectedQuestionUid,
  uploadingImage,
  setStemTextareaRef,
  setAnalysisTextareaRef,
  setStemImageInputRef,
  rememberStemSelection,
  rememberAnalysisSelection,
  openStemImagePicker,
  openOptionImagePicker,
  handleStemImageSelected,
  handleStemPaste,
  handleAnalysisPaste,
  handleOptionPaste,
  questionTypeLabel,
  sectionLabel,
  answerTypeLabel,
  syncStatusTone,
  formatSyncStatus,
  ensureAnswerStillValid,
  loadQuestionResults,
  loadExistingByUid,
  runAction,
  generateGradingRubric,
  publishGradingRubricDraft,
  copyMarkdown,
  resetForm,
  setDraftExamCode,
  addOption,
  removeOption,
  togglePoint
} = useAdminAuthoringStore()

function runPreviewAction() {
  return runAction('preview')
}

function updateExamQuery(nextExamCode) {
  const nextQuery = {
    ...route.query
  }

  if (nextExamCode) {
    nextQuery.exam = nextExamCode
  } else {
    delete nextQuery.exam
  }

  router.replace({
    path: route.path,
    query: nextQuery
  })
}

function handleSearchExamChange(event) {
  updateExamQuery(String(event?.target?.value || '').trim())
}

function handleDraftExamChange(event) {
  const nextExamCode = String(event?.target?.value || '').trim()
  setDraftExamCode(nextExamCode)
  updateExamQuery(nextExamCode)
}

onMounted(async () => {
  await ensureMarkdownRuntime()
})
</script>

<template>
  <div class="page">
    <section class="panel status-strip">
      <article v-for="metric in heroMetrics" :key="metric.label" class="status-segment">
        <span>{{ metric.label }}</span>
        <strong>{{ metric.value }}</strong>
      </article>
    </section>

    <main class="workspace" :class="{ 'focus-mode': Boolean(focusSection) }">
      <aside v-show="!focusSection" class="column search-column">
        <article class="panel utility-card search-panel" aria-label="题目检索面板">
          <div class="utility-head">
            <div>
              <p class="kicker">Question Search</p>
              <h2>检索既有题目</h2>
              <p class="muted small">统一按题目唯一标识回填草稿；年份和题号只保留为展示与筛选坐标。</p>
            </div>
            <button type="button" class="ghost-btn" @click="resetForm">新建题目</button>
          </div>

          <div class="search-grid">
            <label class="full">
              <span>考试</span>
              <select :value="activeExamCode || ''" @change="handleSearchExamChange">
                <option value="">请选择考试</option>
                <option v-for="option in examOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </label>
            <label>
              <span>年份</span>
              <input v-model="filters.year" type="number" min="2000" max="2100" placeholder="不限年份" />
            </label>
            <label>
              <span>题号</span>
              <input v-model="filters.questionId" type="number" min="1" placeholder="不限题号" />
            </label>
            <label>
              <span>分册</span>
              <select v-model="filters.section" :disabled="!hasSelectedExam">
                <option value="">{{ hasSelectedExam ? '全部分册' : '请先选择考试' }}</option>
                <option v-for="section in searchSectionOptions" :key="section.value" :value="section.value">{{ section.label }}</option>
              </select>
            </label>
            <label class="full">
              <span>关键词</span>
              <input v-model="filters.keyword" type="text" placeholder="搜索标题或题干" />
            </label>
          </div>

          <div class="row wrap search-actions">
            <button type="button" class="ghost-btn strong" :disabled="loadingList || !hasSelectedExam" @click="loadQuestionResults">
              {{ loadingList ? '检索中...' : '查询题目' }}
            </button>
            <span class="muted small">{{ hasSelectedExam ? `共 ${items.length} 条结果` : '请选择考试后开始检索' }}</span>
          </div>

          <div class="result-pane">
            <div class="result-list">
              <button v-for="item in items" :key="item.questionUid" type="button" class="result-card"
                :class="{ active: item.questionUid === selectedQuestionUid }" :disabled="loadingExisting"
                @click="loadExistingByUid(item.questionUid)">
                <div class="result-card-head">
                  <strong class="result-label">{{ item.examCode }} · {{ item.year }} · 第 {{ item.questionId }} 题</strong>
                  <span class="type-pill">{{ questionTypeLabel(item.examCode, item.questionType) }}</span>
                </div>
                <p class="result-title">{{ item.title }}</p>
                <p class="result-uid">{{ item.questionUid }}</p>
                <div class="meta-row">
                  <span>{{ sectionLabel(item.examCode, item.section) }}</span>
                  <span>{{ answerTypeLabel(item.answerType) }}</span>
                  <span :class="`tone-${syncStatusTone(item.sourceSummary?.syncStatus)}`">
                    {{ formatSyncStatus(item.sourceSummary?.syncStatus) }}
                  </span>
                </div>
                <div class="meta-row compact">
                  <span>评论 {{ item.relationSummary?.commentCount || 0 }}</span>
                  <span>标签 {{ item.relationSummary?.tagCount || 0 }}</span>
                  <span>错题 {{ item.relationSummary?.wrongBookCount || 0 }}</span>
                  <span>作答 {{ item.relationSummary?.submissionCount || 0 }}</span>
                </div>
              </button>
              <p v-if="!items.length" class="muted small empty-results">
                {{ hasSelectedExam ? '还没有检索结果，输入筛选条件后点击“查询题目”。' : '请选择考试后再进行检索。' }}
              </p>
            </div>

            <p v-if="identityLocked" class="inline-note">当前草稿来自已存在题目；如需录入新题，请点击“新建题目”。</p>
          </div>
        </article>
      </aside>

      <section class="column editor-column">
        <AuthoringEditorPanel v-model:sub-question-text="subQuestionText" v-model:grading-rubric="form.gradingRubric"
          v-model:grading-rubric-draft="form.gradingRubricDraft" v-model:point-search-query="pointSearchQuery"
          v-model:focus-section="focusSection"
          :form="form" :options="options" :point-suggestions="pointSuggestions"
          :exam-options="examOptions"
          :selected-point-entries="selectedPointEntries" :filtered-point-suggestions="filteredPointSuggestions"
          :point-ids="pointIds" :is-choice="isChoice" :available-answer-keys="availableAnswerKeys"
          :section-options="sectionOptions" :question-type-options="questionTypeOptions"
          :answer-type-options="answerTypeOptions" :max-choice-options="MAX_CHOICE_OPTIONS"
          :identity-locked="identityLocked" :has-valid-exam="hasDraftExam"
          :exam-required-message="'请选择考试'" :answer-type-label="answerTypeLabel"
          :question-type-label="questionTypeLabel" :section-label="sectionLabel" :uploading-image="uploadingImage"
          :loading-action="loadingAction" :generating-rubric="generatingRubric" :error-text="errorText"
          :success-text="successText" :grading-rubric-warnings="gradingRubricWarnings"
          :grading-rubric-debug="gradingRubricDebug" :grading-rubric-review-warnings="gradingRubricReviewWarnings"
          :toggle-point="togglePoint" :ensure-answer-still-valid="ensureAnswerStillValid" :add-option="addOption"
          :remove-option="removeOption" :open-stem-image-picker="openStemImagePicker"
          :handle-stem-image-selected="handleStemImageSelected" :remember-stem-selection="rememberStemSelection"
          :remember-analysis-selection="rememberAnalysisSelection" :handle-stem-paste="handleStemPaste"
          :handle-analysis-paste="handleAnalysisPaste" :handle-option-paste="handleOptionPaste"
          :change-exam="handleDraftExamChange"
          :open-option-image-picker="openOptionImagePicker" :set-stem-image-input-ref="setStemImageInputRef"
          :set-stem-textarea-ref="setStemTextareaRef" :set-analysis-textarea-ref="setAnalysisTextareaRef"
          :generate-grading-rubric="generateGradingRubric" :publish-grading-rubric-draft="publishGradingRubricDraft"
          :run-action="runAction" :can-publish="canPublish" :publish-status-text="publishStatusText"
          :publish-disabled-reason="publishDisabledReason" />
      </section>

      <aside v-show="!focusSection" class="column preview-column">
        <AuthoringPreviewPanel :preview-question="previewQuestion" :markdown-output="markdownOutput"
          :preview-dirty="previewDirty" :copy-success="copySuccess" :readiness-summary="readinessSummary"
          :copy-markdown="copyMarkdown" :run-preview-action="runPreviewAction"
          :preview-action-label="previewActionLabel" :preview-action-disabled="previewActionDisabled"
          :section-label="sectionLabel" :answer-type-label="answerTypeLabel"
          :question-type-label="questionTypeLabel" :render-markdown="renderMarkdown" />
      </aside>
    </main>
  </div>
</template>

<style scoped>
:global(body) {
  background: linear-gradient(180deg, #f5f7fb 0%, #eef3f9 100%)
}

.page {
  width: 100%;
  height: 100%;
  min-height: 0;
  color: #1e293b;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 20px;
  overflow: hidden
}

.panel {
  border: 1px solid rgba(148, 163, 184, .18);
  border-radius: 24px;
  background: rgba(255, 255, 255, .9);
  box-shadow: 0 20px 44px rgba(15, 23, 42, .06);
  backdrop-filter: blur(10px)
}

.row {
  display: flex;
  gap: 12px;
  align-items: center
}

.between {
  justify-content: space-between
}

.wrap {
  flex-wrap: wrap
}

.muted {
  color: #64748b
}

.small {
  font-size: 13px
}

.kicker {
  margin: 0 0 6px;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: .14em;
  text-transform: uppercase;
  color: #2563eb
}

.status-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  padding: 12px 14px
}

.status-segment {
  padding: 12px 14px;
  border-radius: 18px;
  background: #f8fbff
}

.status-segment span,
label span {
  font-size: 12px;
  font-weight: 700;
  color: #64748b
}

.status-segment strong {
  display: block;
  min-width: 0;
  margin-top: 4px;
  color: #0f172a;
  line-height: 1.55
}

.workspace {
  height: 100%;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(260px, .78fr) minmax(0, 2.45fr) minmax(340px, 1fr);
  gap: 20px;
  align-items: stretch;
  overflow: hidden
}

.workspace.focus-mode {
  grid-template-columns: minmax(0, 1fr)
}

.column,
.editor-column,
.preview-column {
  min-height: 0;
  display: grid;
  overflow: hidden
}

.search-grid {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(2, minmax(0, 1fr))
}

.search-grid .full {
  grid-column: 1/-1
}

.utility-card {
  padding: 22px
}

.utility-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start
}

.search-panel {
  height: 100%;
  min-height: 0;
  display: grid;
  grid-template-rows: auto auto auto minmax(0, 1fr);
  gap: 18px;
  overflow: hidden
}

.search-actions {
  justify-content: space-between
}

.result-pane {
  min-height: 0;
  display: grid;
  grid-template-rows: minmax(0, 1fr) auto;
  gap: 16px
}

.inline-note {
  margin: 0;
  padding: 12px 14px;
  border-radius: 16px;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 13px;
  font-weight: 600
}

label {
  display: grid;
  gap: 8px
}

input,
select {
  width: 100%;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  color: #0f172a;
  font: inherit;
  padding: 12px 14px;
  transition: border-color .2s ease, box-shadow .2s ease
}

input:focus,
select:focus {
  outline: none;
  border-color: #60a5fa;
  box-shadow: 0 0 0 4px rgba(96, 165, 250, .14)
}

.ghost-btn {
  cursor: pointer;
  transition: all .18s ease;
  border-radius: 999px;
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 800;
  border: 1px solid #dbe3ee;
  background: #fff;
  color: #334155
}

.ghost-btn.strong {
  border-color: #93c5fd;
  background: #eff6ff;
  color: #1d4ed8
}

.ghost-btn:hover {
  transform: translateY(-1px)
}

.ghost-btn:disabled {
  opacity: .6;
  cursor: not-allowed;
  transform: none;
  box-shadow: none
}

.result-list {
  display: grid;
  gap: 10px;
  min-height: 40px;
  overflow-y: auto;
  padding-right: 8px;
  scrollbar-gutter: stable;
  align-content: start;
}

.result-card {
  position: relative;
  width: 100%;
  overflow: visible;
  text-align: right;
  border: 1px solid rgba(148, 163, 184, .18);
  border-radius: 10px;
  padding: 30px 19px 16px;
  background: #fbfdff;
  cursor: pointer;
  transition: all .18s ease;
}

.result-card:hover {
  transform: translateY(-1px);
  box-shadow: 0 12px 24px rgba(15, 23, 42, .06)
}

.result-card.active {
  border-color: #93c5fd;
  background: #eff6ff;
  box-shadow: 0 12px 24px rgba(37, 99, 235, .1)
}

.result-card.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 16px;
  bottom: 16px;
  width: 4px;
  border-radius: 999px;
  background: linear-gradient(180deg, #3b82f6 0%, #2563eb 100%)
}

.result-card:disabled {
  opacity: .7;
  cursor: not-allowed;
  transform: none
}

.result-card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 10px
}

.result-label {
  display: block;
  font-size: 15px;
  line-height: 1.4;
  color: #0f172a
}

.result-title {
  margin: 0 0 8px;
  font-size: 15px;
  font-weight: 800;
  line-height: 1.52;
  color: #0f172a
}

.result-uid {
  margin: 0 0 10px;
  font-size: 12px;
  line-height: 1.45;
  color: #475569;
  word-break: break-all
}

.type-pill {
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
  border-radius: 999px;
  padding: 6px 10px;
  background: #f1f5f9;
  color: #475569;
  font-size: 11px;
  font-weight: 800
}

.meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 12px;
  color: #64748b;
  font-size: 12px;
  line-height: 1.4
}

.meta-row.compact {
  margin-top: 7px;
  gap: 8px 12px
}

.tone-success {
  color: #166534
}

.tone-warn {
  color: #c2410c
}

.tone-info {
  color: #1d4ed8
}

.result-list::-webkit-scrollbar {
  width: 10px
}

.result-list::-webkit-scrollbar-track {
  background: transparent
}

.result-list::-webkit-scrollbar-thumb {
  border: 2px solid transparent;
  border-radius: 999px;
  background: rgba(148, 163, 184, .38);
  background-clip: padding-box
}

@media (max-width:1440px) {
  .workspace {
    grid-template-columns: minmax(240px, .74fr) minmax(0, 2.15fr) minmax(320px, .94fr)
  }
}

@media (max-width:1280px) {
  .page {
    height: auto;
    overflow: visible
  }

  .workspace {
    height: auto;
    grid-template-columns: 1fr;
    min-height: unset;
    overflow: visible
  }

  .column,
  .search-panel,
  .result-pane,
  .result-list {
    min-height: unset;
    overflow: visible
  }

  .search-panel {
    height: auto
  }

  .status-strip,
  .search-grid {
    grid-template-columns: 1fr
  }

  .result-list {
    padding-right: 0
  }
}

@media (max-width:860px) {

  .status-strip,
  .search-grid {
    grid-template-columns: 1fr
  }

  .utility-head,
  .search-actions,
  .row {
    flex-direction: column;
    align-items: flex-start
  }
}
</style>
