<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import AuthoringEditorPanel from './components/authoring/AuthoringEditorPanel.vue'
import AuthoringPreviewPanel from './components/authoring/AuthoringPreviewPanel.vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { useAdminAuthoringStore } from '../stores/admin/useAdminAuthoringStore'

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const {
  MAX_CHOICE_OPTIONS,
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
  heroMetrics,
  markdownOutput,
  pointIds,
  pointSuggestions,
  selectedPointEntries,
  pointSearchQuery,
  filteredPointSuggestions,
  availableAnswerKeys,
  isChoice,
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
  subjectLabel,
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
  addOption,
  removeOption,
  togglePoint
} = useAdminAuthoringStore()

const pageElement = ref(null)
const pageHeight = ref('auto')
const pageStyle = computed(() => (pageHeight.value === 'auto' ? null : { '--page-height': pageHeight.value }))

let resizeFrame = 0

function updatePageHeight() {
  if (typeof window === 'undefined') return

  if (!pageElement.value || window.innerWidth <= 1280) {
    pageHeight.value = 'auto'
    return
  }

  const rect = pageElement.value.getBoundingClientRect()
  const viewportHeight = window.visualViewport?.height || window.innerHeight
  const availableHeight = Math.max(0, Math.floor(viewportHeight - rect.top - 24))
  pageHeight.value = `${availableHeight}px`
}

function schedulePageHeightUpdate() {
  if (typeof window === 'undefined') return
  if (resizeFrame) window.cancelAnimationFrame(resizeFrame)
  resizeFrame = window.requestAnimationFrame(() => {
    resizeFrame = 0
    updatePageHeight()
  })
}

onMounted(async () => {
  await ensureMarkdownRuntime()
  await nextTick()
  schedulePageHeightUpdate()
  window.addEventListener('resize', schedulePageHeightUpdate)
  window.visualViewport?.addEventListener('resize', schedulePageHeightUpdate)
})

onBeforeUnmount(() => {
  if (typeof window === 'undefined') return
  if (resizeFrame) window.cancelAnimationFrame(resizeFrame)
  window.removeEventListener('resize', schedulePageHeightUpdate)
  window.visualViewport?.removeEventListener('resize', schedulePageHeightUpdate)
})
</script>

<template>
  <div ref="pageElement" class="page" :style="pageStyle">
    <section class="panel status-strip">
      <article v-for="metric in heroMetrics" :key="metric.label" class="status-segment">
        <span>{{ metric.label }}</span>
        <strong>{{ metric.value }}</strong>
      </article>
    </section>

    <main class="workspace">
      <div class="left-column">
        <section class="utility-grid">
          <article class="panel utility-card" aria-label="题目检索面板">
            <div class="utility-head">
              <div>
                <p class="kicker">Question Search</p>
                <h2>检索既有题目</h2>
                <p class="muted small">统一按题目唯一标识回填草稿；年份和题号只保留为展示与筛选坐标。</p>
              </div>
              <button type="button" class="ghost-btn" @click="resetForm">新建题目</button>
            </div>

            <div class="search-grid">
              <label>
                <span>年份</span>
                <input v-model="filters.year" type="number" min="2000" max="2100" placeholder="不限年份" />
              </label>
              <label>
                <span>题号</span>
                <input v-model="filters.questionId" type="number" min="1" placeholder="不限题号" />
              </label>
              <label>
                <span>学科</span>
                <select v-model="filters.subject">
                  <option value="">全部学科</option>
                  <option value="ds">数据结构</option>
                  <option value="co">组成原理</option>
                  <option value="os">操作系统</option>
                  <option value="cn">计算机网络</option>
                </select>
              </label>
              <label class="full">
                <span>关键词</span>
                <input v-model="filters.keyword" type="text" placeholder="搜索标题或题干" />
              </label>
            </div>

            <div class="row wrap">
              <button type="button" class="ghost-btn strong" :disabled="loadingList" @click="loadQuestionResults">
                {{ loadingList ? '检索中...' : '查询题目' }}
              </button>
              <span class="muted small">共 {{ items.length }} 条结果</span>
            </div>

            <div class="result-list">
              <button
                v-for="item in items"
                :key="item.questionUid"
                type="button"
                class="result-card"
                :class="{ active: item.questionUid === selectedQuestionUid }"
                :disabled="loadingExisting"
                @click="loadExistingByUid(item.questionUid)"
              >
                <div class="row between">
                  <strong>{{ item.year }} · 第 {{ item.questionId }} 题</strong>
                  <span class="type-pill">{{ questionTypeLabel(item.type) }}</span>
                </div>
                <p class="result-title">{{ item.title }}</p>
                <p class="result-uid">{{ item.questionUid }}</p>
                <div class="meta-row">
                  <span>{{ subjectLabel(item.subject) }}</span>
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
              <p v-if="!items.length" class="muted small empty-results">还没有检索结果，输入筛选条件后点击“查询题目”。</p>
            </div>

            <p v-if="identityLocked" class="inline-note">当前草稿来自已存在题目；如需录入新题，请点击“新建题目”。</p>
          </article>
        </section>

        <AuthoringEditorPanel
          v-model:sub-question-text="subQuestionText"
          v-model:grading-rubric="form.gradingRubric"
          v-model:grading-rubric-draft="form.gradingRubricDraft"
          v-model:point-search-query="pointSearchQuery"
          :form="form"
          :options="options"
          :point-suggestions="pointSuggestions"
          :selected-point-entries="selectedPointEntries"
          :filtered-point-suggestions="filteredPointSuggestions"
          :point-ids="pointIds"
          :is-choice="isChoice"
          :available-answer-keys="availableAnswerKeys"
          :max-choice-options="MAX_CHOICE_OPTIONS"
          :identity-locked="identityLocked"
          :uploading-image="uploadingImage"
          :loading-action="loadingAction"
          :generating-rubric="generatingRubric"
          :error-text="errorText"
          :success-text="successText"
          :grading-rubric-warnings="gradingRubricWarnings"
          :grading-rubric-debug="gradingRubricDebug"
          :grading-rubric-review-warnings="gradingRubricReviewWarnings"
          :toggle-point="togglePoint"
          :ensure-answer-still-valid="ensureAnswerStillValid"
          :add-option="addOption"
          :remove-option="removeOption"
          :open-stem-image-picker="openStemImagePicker"
          :handle-stem-image-selected="handleStemImageSelected"
          :remember-stem-selection="rememberStemSelection"
          :remember-analysis-selection="rememberAnalysisSelection"
          :handle-stem-paste="handleStemPaste"
          :handle-analysis-paste="handleAnalysisPaste"
          :handle-option-paste="handleOptionPaste"
          :open-option-image-picker="openOptionImagePicker"
          :set-stem-image-input-ref="setStemImageInputRef"
          :set-stem-textarea-ref="setStemTextareaRef"
          :set-analysis-textarea-ref="setAnalysisTextareaRef"
          :generate-grading-rubric="generateGradingRubric"
          :publish-grading-rubric-draft="publishGradingRubricDraft"
          :run-action="runAction"
        />
      </div>

      <aside class="side-column">
        <AuthoringPreviewPanel
          :preview-question="previewQuestion"
          :markdown-output="markdownOutput"
          :preview-dirty="previewDirty"
          :copy-success="copySuccess"
          :readiness-summary="readinessSummary"
          :copy-markdown="copyMarkdown"
          :subject-label="subjectLabel"
          :question-type-label="questionTypeLabel"
          :render-markdown="renderMarkdown"
        />
      </aside>
    </main>
  </div>
</template>

<style scoped>
:global(body){background:linear-gradient(180deg,#f5f7fb 0%,#eef3f9 100%)}
.page{width:min(1680px,calc(100% - 32px));margin:0 auto;padding:20px 0 24px;color:#1e293b;display:grid;grid-template-rows:auto minmax(0,1fr);gap:20px;min-height:0;height:var(--page-height,auto);overflow:hidden}.panel{border:1px solid rgba(148,163,184,.18);border-radius:24px;background:rgba(255,255,255,.9);box-shadow:0 20px 44px rgba(15,23,42,.06);backdrop-filter:blur(10px)}.row{display:flex;gap:12px;align-items:center}.between{justify-content:space-between}.wrap{flex-wrap:wrap}.muted{color:#64748b}.small{font-size:13px}.kicker{margin:0 0 6px;font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:#2563eb}
.status-strip{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;padding:12px 14px}.status-segment{padding:12px 14px;border-radius:18px;background:#f8fbff}.status-segment span,label span{font-size:12px;font-weight:700;color:#64748b}.status-segment strong{display:block;min-width:0;margin-top:4px;color:#0f172a;line-height:1.55}
.workspace{display:grid;grid-template-columns:minmax(0,1.16fr) minmax(360px,.84fr);gap:20px;align-items:stretch;min-height:0;height:100%}.left-column,.utility-grid{display:grid;gap:20px}.left-column{min-height:0;overflow-y:auto;padding-right:8px;margin-right:-8px;scrollbar-gutter:stable;overscroll-behavior:contain}.side-column{min-height:0;display:grid}.search-grid{display:grid;gap:14px;grid-template-columns:repeat(2,minmax(0,1fr));margin-top:18px}.search-grid .full{grid-column:1/-1}
.utility-card{padding:22px}.utility-head{display:flex;justify-content:space-between;gap:16px;align-items:flex-start}.inline-note{margin:16px 0 0;padding:12px 14px;border-radius:16px;background:#eff6ff;color:#1d4ed8;font-size:13px;font-weight:600}
label{display:grid;gap:8px}input,select{width:100%;border:1px solid #dbe3ee;border-radius:16px;background:#fff;color:#0f172a;font:inherit;padding:12px 14px;transition:border-color .2s ease,box-shadow .2s ease}input:focus,select:focus{outline:none;border-color:#60a5fa;box-shadow:0 0 0 4px rgba(96,165,250,.14)}
.ghost-btn{cursor:pointer;transition:all .18s ease;border-radius:999px;padding:10px 16px;font-size:13px;font-weight:800;border:1px solid #dbe3ee;background:#fff;color:#334155}.ghost-btn.strong{border-color:#93c5fd;background:#eff6ff;color:#1d4ed8}.ghost-btn:hover{transform:translateY(-1px)}.ghost-btn:disabled{opacity:.6;cursor:not-allowed;transform:none;box-shadow:none}
.result-list{display:grid;gap:12px;margin-top:18px}.result-card{width:100%;text-align:left;border:1px solid rgba(148,163,184,.18);border-radius:18px;padding:14px 15px;background:#fbfdff;cursor:pointer;transition:all .18s ease}.result-card:hover{transform:translateY(-1px);box-shadow:0 12px 24px rgba(15,23,42,.06)}.result-card.active{border-color:#93c5fd;background:#eff6ff;box-shadow:0 12px 24px rgba(37,99,235,.1)}.result-card:disabled{opacity:.7;cursor:not-allowed;transform:none}.result-title{margin:10px 0 6px;font-size:15px;font-weight:800;color:#0f172a}.result-uid{margin:0 0 8px;font-size:12px;color:#475569;word-break:break-all}.type-pill{display:inline-flex;align-items:center;border-radius:999px;padding:6px 10px;background:#f1f5f9;color:#475569;font-size:11px;font-weight:800}.meta-row{display:flex;flex-wrap:wrap;gap:10px;color:#64748b;font-size:12px}.meta-row.compact{margin-top:6px}.tone-success{color:#166534}.tone-warn{color:#c2410c}.tone-info{color:#1d4ed8}
@media (max-width:1280px){.page{height:auto;overflow:visible}.workspace{grid-template-columns:1fr;height:auto}.left-column{overflow:visible;padding-right:0;margin-right:0}.status-strip,.search-grid{grid-template-columns:1fr}}
@media (max-width:860px){.page{width:calc(100% - 24px);padding:16px 0 104px}.status-strip,.search-grid{grid-template-columns:1fr}.utility-head,.row{flex-direction:column;align-items:flex-start}}
.left-column::-webkit-scrollbar{width:10px}.left-column::-webkit-scrollbar-track{background:transparent}.left-column::-webkit-scrollbar-thumb{border:2px solid transparent;border-radius:999px;background:rgba(148,163,184,.38);background-clip:padding-box}
</style>
