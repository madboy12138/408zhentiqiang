<script setup>
import { onMounted } from 'vue'
import AuthoringEditorPanel from './components/authoring/AuthoringEditorPanel.vue'
import AuthoringPreviewPanel from './components/authoring/AuthoringPreviewPanel.vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { useAdminAuthoringStore } from '../stores/admin/useAdminAuthoringStore'

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const {
  MAX_CHOICE_OPTIONS,
  form,
  loadForm,
  options,
  subQuestionText,
  loadingAction,
  loadingExisting,
  errorText,
  successText,
  copySuccess,
  generatingRubric,
  gradingRubricDebug,
  gradingRubricReviewWarnings,
  gradingRubricWarnings,
  previewQuestion,
  previewDirty,
  readinessChecklist,
  heroMetrics,
  operationFacts,
  markdownOutput,
  targetPath,
  savedPath,
  sourceSummary,
  pointIds,
  pointSuggestions,
  availableAnswerKeys,
  isChoice,
  uploadingImage,
  setStemTextareaRef,
  setAnalysisTextareaRef,
  setStemImageInputRef,
  rememberStemSelection,
  rememberAnalysisSelection,
  openStemImagePicker,
  handleStemImageSelected,
  handleStemPaste,
  handleAnalysisPaste,
  handleOptionPaste,
  questionTypeLabel,
  subjectLabel,
  syncStatusTone,
  formatSyncStatus,
  formatLoadedFrom,
  ensureAnswerStillValid,
  syncLoaderWithCurrentForm,
  loadExisting,
  runAction,
  generateGradingRubric,
  publishGradingRubricDraft,
  copyMarkdown,
  resetForm,
  addOption,
  removeOption,
  togglePoint
} = useAdminAuthoringStore()

onMounted(async () => {
  await ensureMarkdownRuntime()
})
</script>

<template>
  <div class="page">
    <section class="panel hero">
      <div>
        <p class="kicker">Authoring Flow</p>
        <h2>录入新题</h2>
        <p class="muted">填写基础信息、题干和答案后，可随时预览、保存并发布。</p>
      </div>
      <div class="metric-grid">
        <article v-for="metric in heroMetrics" :key="metric.label" class="metric">
          <span>{{ metric.label }}</span>
          <strong>{{ metric.value }}</strong>
        </article>
      </div>
    </section>

    <main class="workspace">
      <div class="left-column">
        <section class="utility-grid">
          <article class="panel card">
            <div class="row between">
              <div>
                <p class="kicker">Load Existing</p>
                <h2>继续编辑已有题目</h2>
              </div>
              <button type="button" class="ghost-btn" @click="syncLoaderWithCurrentForm">带入当前编号</button>
            </div>
            <p class="muted small">会优先带入已保存的源文件；若未找到，再尝试读取已发布内容。</p>
            <div class="grid2">
              <label><span>年份</span><input v-model.number="loadForm.year" type="number" min="2000" max="2100" /></label>
              <label><span>题号</span><input v-model.number="loadForm.questionId" type="number" min="1" /></label>
            </div>
            <div class="row wrap">
              <button type="button" class="ghost-btn strong" :disabled="loadingExisting" @click="loadExisting">
                {{ loadingExisting ? '加载中...' : '读取题目' }}
              </button>
              <button type="button" class="ghost-btn" @click="resetForm">清空重置</button>
            </div>
            <div class="fact-grid">
              <div class="fact">
                <span>内容来源</span><strong>{{ sourceSummary ? formatLoadedFrom(sourceSummary.loadedFrom) : '尚未读取' }}</strong>
              </div>
              <div class="fact">
                <span>发布状态</span><strong>{{ sourceSummary ? formatSyncStatus(sourceSummary.syncStatus) : '待确认' }}</strong>
              </div>
            </div>
          </article>

          <article class="panel card">
            <div class="row between">
              <div>
                <p class="kicker">Readiness</p>
                <h2>发布前检查</h2>
              </div>
              <span class="pill">{{ readinessChecklist.filter((item) => item.ok).length }}/{{ readinessChecklist.length }}</span>
            </div>
            <ul class="check-list">
              <li v-for="item in readinessChecklist" :key="item.label" class="check-item" :class="{ ok: item.ok, pending: !item.ok }">
                <span class="dot">{{ item.ok ? '✓' : '·' }}</span>
                <div><strong>{{ item.label }}</strong><small>{{ item.detail }}</small></div>
              </li>
            </ul>
          </article>
        </section>

        <AuthoringEditorPanel
          v-model:sub-question-text="subQuestionText"
          v-model:grading-rubric="form.gradingRubric"
          v-model:grading-rubric-draft="form.gradingRubricDraft"
          :form="form"
          :options="options"
          :point-suggestions="pointSuggestions"
          :point-ids="pointIds"
          :is-choice="isChoice"
          :available-answer-keys="availableAnswerKeys"
          :max-choice-options="MAX_CHOICE_OPTIONS"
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
          :set-stem-image-input-ref="setStemImageInputRef"
          :set-stem-textarea-ref="setStemTextareaRef"
          :set-analysis-textarea-ref="setAnalysisTextareaRef"
          :generate-grading-rubric="generateGradingRubric"
          :publish-grading-rubric-draft="publishGradingRubricDraft"
          :run-action="runAction"
        />
      </div>

      <AuthoringPreviewPanel
        :preview-question="previewQuestion"
        :markdown-output="markdownOutput"
        :target-path="targetPath"
        :saved-path="savedPath"
        :source-summary="sourceSummary"
        :preview-dirty="previewDirty"
        :copy-success="copySuccess"
        :operation-facts="operationFacts"
        :copy-markdown="copyMarkdown"
        :subject-label="subjectLabel"
        :question-type-label="questionTypeLabel"
        :render-markdown="renderMarkdown"
        :sync-status-tone="syncStatusTone"
        :format-sync-status="formatSyncStatus"
      />
    </main>
  </div>
</template>

<style scoped>
:global(body){background:radial-gradient(circle at top left,rgba(59,130,246,.12),transparent 22%),radial-gradient(circle at top right,rgba(16,185,129,.12),transparent 22%),linear-gradient(180deg,#f8fbff 0%,#eef4fb 100%)}
.page{width:min(1720px,100%);margin:0 auto;color:#1e293b}.panel{border:1px solid rgba(148,163,184,.2);border-radius:24px;background:rgba(255,255,255,.88);box-shadow:0 20px 48px rgba(15,23,42,.08);backdrop-filter:blur(12px)}.hero,.card{padding:22px}.hero{margin-bottom:18px}.row,.between{display:flex;gap:12px}.between{justify-content:space-between;align-items:flex-start}.row{align-items:center}.wrap{flex-wrap:wrap}.muted{color:#64748b}.small{font-size:13px}
.hero{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(260px,.9fr);gap:18px}.metric-grid,.fact-grid{display:grid;gap:12px}.metric-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.metric,.fact{border:1px solid #e5edf7;border-radius:18px;background:#fcfdff;padding:16px}.metric span,.fact span,label span{font-size:12px;font-weight:700;color:#64748b}.metric strong,.fact strong{display:block;margin-top:6px;color:#0f172a;line-height:1.6}.kicker{margin:0 0 6px;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:#2563eb}
.workspace,.utility-grid,.grid2{display:grid;gap:18px}.workspace{grid-template-columns:minmax(0,1.1fr) minmax(360px,.9fr)}.left-column{display:grid;gap:18px}.utility-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.grid2{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:14px}
label{display:grid;gap:8px}input{width:100%;border:1px solid #dbe3ee;border-radius:16px;background:#fff;color:#0f172a;font:inherit;padding:12px 14px;transition:border-color .2s ease,box-shadow .2s ease}input:focus{outline:none;border-color:#60a5fa;box-shadow:0 0 0 4px rgba(96,165,250,.15)}
.ghost-btn{cursor:pointer;transition:all .18s ease;border-radius:999px;padding:10px 16px;font-size:13px;font-weight:800;border:1px solid #dbe3ee;background:#fff;color:#334155}.ghost-btn.strong{border-color:#93c5fd;background:#eff6ff;color:#1d4ed8}.ghost-btn:hover{transform:translateY(-1px)}.ghost-btn:disabled{opacity:.6;cursor:not-allowed;transform:none;box-shadow:none}
.check-list{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:10px}.check-item{display:flex;gap:12px;align-items:flex-start;border:1px solid #e5edf7;border-radius:16px;padding:12px 14px;background:#fcfdff}.check-item.ok{background:#f0fdf4;border-color:#bbf7d0}.check-item.pending{background:#fffbeb;border-color:#fde68a}.dot{width:24px;height:24px;flex-shrink:0;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;background:#e2e8f0;color:#334155;font-weight:800}.check-item.ok .dot{background:#16a34a;color:#fff}.check-item.pending .dot{background:#f59e0b;color:#fff}
@keyframes blink{0%,46%{opacity:1}47%,100%{opacity:0}}
@media (max-width:1280px){.hero,.workspace,.utility-grid{grid-template-columns:1fr}}
@media (max-width:860px){.page{padding:16px}.topbar,.row,.between{flex-direction:column;align-items:flex-start}.metric-grid,.grid2,.fact-grid{grid-template-columns:1fr}.topbar,.hero,.card{padding:18px}}
</style>
