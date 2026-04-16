<script setup>
import { computed } from 'vue'
import FormulaMathField from '../shared/FormulaMathField.vue'
import {
  BLANK_FORMULA_INPUT_MODE,
  BLANK_FORMULA_NORMALIZATION_PROFILE
} from '../../utils/gradingRubric'

const props = defineProps({
  rubricModel: { type: Object, required: true },
  renderMarkdown: {
    type: Function,
    default: (source) => String(source || '')
  }
})

const rubric = props.rubricModel

const publishedRubric = computed({
  get: () => rubric.publishedRubric,
  set: (value) => {
    rubric.publishedRubric = value
  }
})

const draftRubric = computed({
  get: () => rubric.draftRubric,
  set: (value) => {
    rubric.draftRubric = value
  }
})

function updateDraftExtension(patch = {}) {
  draftRubric.value = {
    ...draftRubric.value,
    extension: {
      ...(draftRubric.value?.extension || {}),
      ...patch
    }
  }
}

const draftCorrectAnswer = computed({
  get: () => String(draftRubric.value?.extension?.correctAnswer || ''),
  set: (value) => {
    updateDraftExtension({ correctAnswer: String(value || '').trim() })
  }
})

const draftAliasesText = computed({
  get: () => {
    const values = Array.isArray(draftRubric.value?.extension?.acceptedAliases)
      ? draftRubric.value.extension.acceptedAliases
      : []
    return values.join('\n')
  },
  set: (value) => {
    updateDraftExtension({
      acceptedAliases: String(value || '')
        .split(/\r?\n+/)
        .map((item) => item.trim())
        .filter(Boolean)
    })
  }
})

const draftGradingNotes = computed({
  get: () => String(draftRubric.value?.extension?.gradingNotes || ''),
  set: (value) => {
    updateDraftExtension({ gradingNotes: String(value || '').trim() })
  }
})

const draftAcceptedAnswers = computed(() => {
  const extension = draftRubric.value?.extension || {}
  const aliases = Array.isArray(extension.acceptedAliases) ? extension.acceptedAliases : []
  return aliases.filter(Boolean)
})

const publishedAcceptedAnswers = computed(() => {
  const extension = publishedRubric.value?.extension || {}
  const aliases = Array.isArray(extension.acceptedAliases) ? extension.acceptedAliases : []
  return aliases.filter(Boolean)
})

const canPublishDraft = computed(() => Boolean(draftCorrectAnswer.value.trim()))

function renderFormulaBlock(value) {
  const text = String(value || '').trim()
  return text ? props.renderMarkdown(`$$${text}$$`) : '<p class="formula-empty">未填写</p>'
}
</script>

<template>
  <details class="rubric-shell">
    <summary class="rubric-summary">
      <div>
        <strong>填空题评分配置</strong>
        <p>录入标准答案、等价答案与判分说明，交卷时即时判分。</p>
      </div>
      <div class="summary-badges">
        <span class="summary-badge published">{{ rubric.formatStatus(rubric.publishedSummary) }}</span>
        <span class="summary-badge draft">
          {{ draftAcceptedAnswers.length ? `${draftAcceptedAnswers.length} 个等价答案` : '待补全草稿' }}
        </span>
      </div>
    </summary>

    <div class="rubric-body">
      <div class="workflow-grid">
        <article class="status-card published">
          <span>正式评分依据</span>
          <strong>{{ rubric.formatStatus(rubric.publishedSummary) }}</strong>
          <small>标准答案 {{ publishedRubric.extension?.correctAnswer ? '已配置' : '未配置' }}</small>
          <small>等价答案 {{ publishedAcceptedAnswers.length }} 条</small>
        </article>
        <article class="status-card draft">
          <span>评分依据草稿</span>
          <strong>{{ rubric.formatStatus(rubric.draftSummary) }}</strong>
          <small>标准答案 {{ draftCorrectAnswer ? '已配置' : '未配置' }}</small>
          <small>等价答案 {{ draftAcceptedAnswers.length }} 条</small>
        </article>
      </div>

      <div v-if="rubric.gradingRubricWarnings?.length" class="warning-box">
        <strong>草稿完整性提示</strong>
        <ul>
          <li v-for="item in rubric.gradingRubricWarnings" :key="item">{{ item }}</li>
        </ul>
      </div>

      <div class="rubric-toolbar">
        <div>
          <p class="rubric-kicker">Blank Rubric</p>
          <h4>公式填空评分草稿</h4>
        </div>
        <button
          type="button"
          class="ghost-btn strong"
          :disabled="!canPublishDraft"
          @click="rubric.publishGradingRubricDraft"
        >
          发布草稿为正式评分依据
        </button>
      </div>

      <div class="rubric-top-grid">
        <label>
          <span>草稿版本</span>
          <input :value="draftRubric.version" type="text" readonly />
        </label>
        <label>
          <span>草稿状态</span>
          <input :value="draftRubric.status" type="text" readonly />
        </label>
        <label>
          <span>输入方式</span>
          <input :value="BLANK_FORMULA_INPUT_MODE" type="text" readonly />
        </label>
        <label class="full">
          <span>规范化策略</span>
          <input :value="BLANK_FORMULA_NORMALIZATION_PROFILE" type="text" readonly />
        </label>
      </div>

      <div class="editor-grid">
        <div class="editor-column">
          <label class="full">
            <span>标准答案</span>
            <FormulaMathField
              v-model="draftCorrectAnswer"
              placeholder="请输入标准答案 LaTeX"
              aria-label="标准答案公式输入框"
            />
          </label>
          <label class="full">
            <span>等价答案列表</span>
            <textarea
              v-model="draftAliasesText"
              rows="5"
              placeholder="每行一个等价答案，例如：&#10;\\frac{1}{2}&#10;0.5"
            ></textarea>
          </label>
          <label class="full">
            <span>判分说明</span>
            <textarea
              v-model="draftGradingNotes"
              rows="4"
              placeholder="例如：不做符号等价推导；复杂等价关系请在等价答案中显式补齐。"
            ></textarea>
          </label>
        </div>

        <div class="preview-column">
          <article class="preview-card">
            <div class="preview-card-head">
              <strong>草稿预览</strong>
              <span>KaTeX</span>
            </div>
            <section class="preview-section">
              <span>标准答案</span>
              <div class="formula-render" v-html="renderFormulaBlock(draftCorrectAnswer)"></div>
            </section>
            <section class="preview-section">
              <span>等价答案</span>
              <ul v-if="draftAcceptedAnswers.length" class="formula-answer-list">
                <li v-for="item in draftAcceptedAnswers" :key="item" class="formula-render" v-html="renderFormulaBlock(item)"></li>
              </ul>
              <p v-else class="formula-empty">未填写</p>
            </section>
            <section class="preview-section">
              <span>判分说明</span>
              <p class="formula-notes">{{ draftGradingNotes || '未填写' }}</p>
            </section>
          </article>

          <article v-if="rubric.hasPublishedContent" class="preview-card published-card">
            <div class="preview-card-head">
              <strong>正式版预览</strong>
              <span>{{ rubric.formatStatus(rubric.publishedSummary) }}</span>
            </div>
            <section class="preview-section">
              <span>标准答案</span>
              <div class="formula-render" v-html="renderFormulaBlock(publishedRubric.extension?.correctAnswer)"></div>
            </section>
            <section class="preview-section">
              <span>等价答案</span>
              <ul v-if="publishedAcceptedAnswers.length" class="formula-answer-list">
                <li v-for="item in publishedAcceptedAnswers" :key="item" class="formula-render" v-html="renderFormulaBlock(item)"></li>
              </ul>
              <p v-else class="formula-empty">未填写</p>
            </section>
            <section class="preview-section">
              <span>判分说明</span>
              <p class="formula-notes">{{ publishedRubric.extension?.gradingNotes || '未填写' }}</p>
            </section>
          </article>
        </div>
      </div>
    </div>
  </details>
</template>

<style scoped>
.rubric-shell {
  border: 1px solid #dbe3ee;
  border-radius: 20px;
  background: #fff;
}

.rubric-summary {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  cursor: pointer;
  list-style: none;
}

.rubric-summary::-webkit-details-marker {
  display: none;
}

.rubric-summary strong {
  color: #0f172a;
  font-size: 15px;
}

.rubric-summary p {
  margin: 0.28rem 0 0;
  color: #64748b;
  font-size: 13px;
  line-height: 1.6;
}

.summary-badges {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.summary-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  padding: 6px 10px;
  font-size: 12px;
  font-weight: 800;
}

.summary-badge.published {
  border: 1px solid #bbf7d0;
  background: #f0fdf4;
  color: #166534;
}

.summary-badge.draft {
  border: 1px solid #bfdbfe;
  background: #eff6ff;
  color: #1d4ed8;
}

.rubric-body {
  display: grid;
  gap: 14px;
  padding: 0 16px 16px;
}

.workflow-grid,
.rubric-top-grid,
.editor-grid {
  display: grid;
  gap: 12px;
}

.workflow-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.status-card,
.warning-box,
.preview-card {
  border: 1px solid #e5edf7;
  border-radius: 18px;
  background: #fcfdff;
  padding: 14px;
}

.status-card {
  display: grid;
  gap: 4px;
}

.status-card span {
  font-size: 12px;
  font-weight: 700;
  color: #64748b;
}

.status-card strong {
  color: #0f172a;
}

.status-card small {
  color: #64748b;
  line-height: 1.6;
}

.status-card.published {
  background: #f8fffb;
  border-color: #bbf7d0;
}

.status-card.draft {
  background: #f8fbff;
  border-color: #bfdbfe;
}

.warning-box {
  background: #fffbeb;
  border-color: #fde68a;
  color: #92400e;
}

.warning-box ul {
  margin: 8px 0 0;
  padding-left: 18px;
}

.rubric-toolbar,
.preview-card-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.rubric-kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #2563eb;
}

.rubric-toolbar h4 {
  margin: 0;
  color: #0f172a;
}

.rubric-top-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.editor-grid {
  grid-template-columns: minmax(0, 1.1fr) minmax(280px, 0.9fr);
}

.editor-column,
.preview-column,
.preview-section {
  display: grid;
  gap: 12px;
}

.preview-column {
  align-content: start;
}

.preview-card-head strong {
  color: #0f172a;
}

.preview-card-head span,
label span {
  color: #64748b;
  font-size: 12px;
  font-weight: 700;
}

.preview-section span {
  color: #475569;
  font-size: 12px;
  font-weight: 700;
}

.formula-render :deep(p) {
  margin: 0;
}

.formula-answer-list {
  margin: 0;
  padding-left: 18px;
  display: grid;
  gap: 8px;
}

.formula-empty,
.formula-notes {
  margin: 0;
  color: #64748b;
  line-height: 1.6;
}

.published-card {
  background: #f8fffb;
}

.full {
  grid-column: 1 / -1;
}

label {
  display: grid;
  gap: 8px;
}

input,
textarea {
  width: 100%;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  color: #0f172a;
  font: inherit;
  padding: 11px 13px;
}

textarea {
  resize: vertical;
  min-height: 72px;
}

input:focus,
textarea:focus {
  outline: none;
  border-color: #60a5fa;
  box-shadow: 0 0 0 4px rgba(96, 165, 250, 0.15);
}

input[readonly] {
  background: #f8fafc;
  color: #64748b;
}

.ghost-btn {
  cursor: pointer;
  border-radius: 999px;
  border: 1px solid #dbe3ee;
  background: #fff;
  color: #334155;
  padding: 10px 14px;
  font-weight: 800;
}

.ghost-btn.strong {
  border-color: #2563eb;
  background: #eff6ff;
  color: #1d4ed8;
}

.ghost-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@media (max-width: 860px) {
  .rubric-summary,
  .rubric-toolbar,
  .preview-card-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .workflow-grid,
  .rubric-top-grid,
  .editor-grid {
    grid-template-columns: 1fr;
  }
}
</style>
