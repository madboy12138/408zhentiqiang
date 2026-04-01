<script setup>
import { onMounted } from 'vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import SubjectiveGradingRubricPanel from './components/authoring/SubjectiveGradingRubricPanel.vue'
import { useAdminQuestionsStore } from '../stores/admin/useAdminQuestionsStore'

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const {
  MAX_CHOICE_OPTIONS,
  filters,
  form,
  options,
  subQuestionText,
  originalIdentity,
  selectedQuestionUid,
  selectedSummary,
  sourceSummary,
  relationSummary,
  migrationSummary,
  markdownOutput,
  targetPath,
  preview,
  successText,
  errorText,
  generatingRubric,
  gradingRubricDebug,
  gradingRubricReviewWarnings,
  gradingRubricWarnings,
  uploadingImage,
  stemTextareaRef,
  analysisTextareaRef,
  loadingList,
  loadingDetail,
  saving,
  previewing,
  items,
  pointIds,
  pointSuggestions,
  choiceOptions,
  availableAnswerKeys,
  subQuestions,
  isChoice,
  selectedQuestionLabel,
  countsLine,
  identityChanged,
  formatSourceSummary,
  questionTypeLabel,
  subjectLabel,
  loadList,
  loadDetail,
  runPreview,
  saveChanges,
  generateGradingRubric,
  publishGradingRubricDraft,
  togglePoint,
  addOption,
  removeOption,
  rememberStemSelection,
  rememberAnalysisSelection,
  handleOptionPaste,
  handleStemPaste,
  handleAnalysisPaste
} = useAdminQuestionsStore()

onMounted(async () => {
  await ensureMarkdownRuntime()
  await loadList()
})
</script>

<template>
  <div class="page">
    <section class="panel filters-card">
      <div>
        <p class="kicker">Question Library</p>
        <h1>题库管理台</h1>
      </div>
      <div class="filters-grid">
        <label>
          <span>年份</span>
          <input v-model="filters.year" type="number" min="2000" max="2100" placeholder="不限年份" />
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
        <label class="wide">
          <span>关键词</span>
          <input v-model="filters.keyword" type="text" placeholder="搜索标题或题干" />
        </label>
      </div>
      <div class="row wrap">
        <button type="button" class="primary-btn" :disabled="loadingList" @click="loadList()">
          {{ loadingList ? '查询中...' : '查询题目' }}
        </button>
        <span class="muted small">共 {{ items.length }} 条结果</span>
      </div>
    </section>

    <main class="workspace">
      <aside class="panel side-list">
        <div class="row between side-head">
          <div>
            <p class="kicker">Results</p>
            <h3>题目列表</h3>
          </div>
          <span class="pill">{{ items.length }} 题</span>
        </div>

        <div v-if="!items.length" class="empty-list">没有找到符合条件的题目。</div>

        <button
          v-for="item in items"
          :key="item.questionUid"
          type="button"
          class="question-card"
          :class="{ active: item.questionUid === selectedQuestionUid }"
          @click="loadDetail(item.questionUid)"
        >
          <div class="row between">
            <strong>{{ item.year }} · 第 {{ item.questionId }} 题</strong>
            <span class="type-pill">{{ questionTypeLabel(item.type) }}</span>
          </div>
          <p class="title">{{ item.title }}</p>
          <div class="meta-row">
            <span>{{ subjectLabel(item.subject) }}</span>
            <span>{{ formatSourceSummary(item.sourceSummary) }}</span>
          </div>
          <div class="meta-row compact">
            <span>评论 {{ item.relationSummary?.commentCount || 0 }}</span>
            <span>标签 {{ item.relationSummary?.tagCount || 0 }}</span>
            <span>错题 {{ item.relationSummary?.wrongBookCount || 0 }}</span>
            <span>作答 {{ item.relationSummary?.submissionCount || 0 }}</span>
          </div>
        </button>
      </aside>

      <section class="panel editor-card">
        <div class="row between section-headline">
          <div>
            <p class="kicker">Edit Workspace</p>
            <h2>编辑题目</h2>
            <p class="muted small">修改后可先预览，再保存。若调整年份或题号，相关学习记录会同步迁移。</p>
          </div>
          <div class="row wrap">
            <button type="button" class="ghost-btn" :disabled="previewing || !selectedQuestionUid" @click="runPreview">
              {{ previewing ? '预览中...' : '刷新预览' }}
            </button>
            <button type="button" class="primary-btn" :disabled="saving || !selectedQuestionUid" @click="saveChanges">
              {{ saving ? '保存中...' : '保存更改' }}
            </button>
          </div>
        </div>

        <div class="meta-banner">
          <div><span>系统编号</span><strong>{{ selectedQuestionUid || '未选择' }}</strong></div>
          <div><span>内容状态</span><strong>{{ formatSourceSummary(sourceSummary) }}</strong></div>
          <div><span>关联数据</span><strong>{{ countsLine }}</strong></div>
        </div>

        <div v-if="identityChanged" class="warning-card">
          <strong>题号调整中</strong>
          <p>当前将从 {{ originalIdentity.year }} / {{ originalIdentity.questionId }} 调整为 {{ form.year }} / {{ form.questionId }}，相关标签、错题和作答记录会一并迁移。</p>
        </div>

        <div class="form-grid">
          <label><span>年份</span><input v-model.number="form.year" type="number" min="2000" max="2100" /></label>
          <label><span>题号</span><input v-model.number="form.questionId" type="number" min="1" /></label>
          <label>
            <span>题型</span>
            <select v-model="form.type">
              <option value="choice">选择题</option>
              <option value="subjective">主观题</option>
            </select>
          </label>
          <label>
            <span>学科</span>
            <select v-model="form.subject">
              <option value="ds">数据结构</option>
              <option value="co">组成原理</option>
              <option value="os">操作系统</option>
              <option value="cn">计算机网络</option>
            </select>
          </label>
          <label class="full"><span>标题</span><input v-model="form.title" type="text" placeholder="请输入题目标题" /></label>
          <label class="full">
            <span>知识点编号</span>
            <textarea v-model="form.pointIdsText" rows="2" placeholder="支持逗号、空格或换行分隔"></textarea>
          </label>
        </div>

        <section class="sub-section">
          <div class="row between">
            <div>
              <h3>知识点</h3>
              <p class="muted small">这里只更新题目的知识点信息，不影响用户已有学习记录。</p>
            </div>
            <span class="pill">{{ pointIds.length }} 个</span>
          </div>
          <div class="point-grid">
            <button
              v-for="point in pointSuggestions"
              :key="point.id"
              type="button"
              class="point-chip"
              :class="{ active: pointIds.includes(point.id) }"
              @click="togglePoint(point.id)"
            >
              <strong>{{ point.id }}</strong>
              <span>{{ point.name }}</span>
            </button>
          </div>
        </section>

        <section class="sub-section">
          <div class="row between">
            <div>
              <h3>题目正文</h3>
              <p class="muted small">支持格式化文本、公式、代码块和图片。</p>
            </div>
          </div>
          <div class="form-grid">
            <label class="full">
              <span>题干</span>
              <textarea
                ref="stemTextareaRef"
                v-model="form.stem"
                rows="8"
                placeholder="请输入题干内容"
                @focus="rememberStemSelection"
                @click="rememberStemSelection"
                @keyup="rememberStemSelection"
                @paste="handleStemPaste"
                @select="rememberStemSelection"
              ></textarea>
            </label>
            <label class="full">
              <span>解析</span>
              <textarea
                ref="analysisTextareaRef"
                v-model="form.analysis"
                rows="6"
                placeholder="请输入解析"
                @focus="rememberAnalysisSelection"
                @click="rememberAnalysisSelection"
                @keyup="rememberAnalysisSelection"
                @paste="handleAnalysisPaste"
                @select="rememberAnalysisSelection"
              ></textarea>
            </label>
          </div>
        </section>

        <section v-if="isChoice" class="sub-section">
          <div class="row between">
            <div>
              <h3>选择题结构</h3>
              <p class="muted small">最多 6 个选项，可直接粘贴图片。</p>
            </div>
            <button type="button" class="ghost-btn" :disabled="options.length >= MAX_CHOICE_OPTIONS" @click="addOption">新增选项</button>
          </div>
          <div class="option-grid">
            <div v-for="(option, index) in options" :key="option.key" class="option-card">
              <div class="row between">
                <strong>{{ option.key }}</strong>
                <button type="button" class="text-btn" :disabled="options.length <= 2" @click="removeOption(index)">删除</button>
              </div>
              <textarea v-model="option.text" rows="3" :placeholder="`选项 ${option.key}`" @paste="handleOptionPaste(option, $event)"></textarea>
            </div>
          </div>
          <label class="answer-field">
            <span>正确答案</span>
            <select v-model="form.answer">
              <option v-for="key in availableAnswerKeys" :key="key" :value="key">{{ key }}</option>
            </select>
          </label>
        </section>

        <section v-else class="sub-section">
          <div class="row between">
            <div>
              <h3>主观题小问</h3>
              <p class="muted small">默认由 AI 根据完整题干自动识别；这里保留为生成后的高级微调入口。</p>
            </div>
          </div>
          <details class="manual-subquestions">
            <summary>高级编辑：手动微调题目小问</summary>
            <textarea
              v-model="subQuestionText"
              rows="6"
              placeholder="通常无需预先填写。AI 生成评分依据时会根据完整题干自动拆出全部小问；这里只用于生成后人工微调。"
            ></textarea>
          </details>
          <SubjectiveGradingRubricPanel
            v-model:grading-rubric="form.gradingRubric"
            v-model:grading-rubric-draft="form.gradingRubricDraft"
            :generating="generatingRubric"
            :debug-data="gradingRubricDebug"
            :warnings="gradingRubricWarnings"
            :review-warnings="gradingRubricReviewWarnings"
            :generate-rubric="generateGradingRubric"
            :publish-draft="publishGradingRubricDraft"
          />
        </section>

        <section class="preview-grid">
          <article class="preview-card">
            <div class="row between">
              <div>
                <h3>内容预览</h3>
                <p class="muted small">确认题干、选项和解析的展示效果。</p>
              </div>
              <span class="pill">{{ targetPath || '未生成路径' }}</span>
            </div>
            <div class="preview-question">
              <strong>{{ form.year }} · 第 {{ form.questionId }} 题 · {{ subjectLabel(form.subject) }}</strong>
              <h4>{{ form.title || '未填写标题' }}</h4>
              <div class="markdown-box" v-html="renderMarkdown(form.stem || '请填写题干')"></div>
              <div v-if="isChoice" class="choice-preview">
                <div v-for="option in choiceOptions" :key="option.key" class="choice-preview-item">
                  <span>{{ option.key }}</span>
                  <div v-html="renderMarkdown(option.text || '请填写选项')"></div>
                </div>
              </div>
              <div v-else class="subjective-preview">
                <div v-for="item in subQuestions" :key="item.id" class="subjective-line">{{ item.id }}. {{ item.stem }}</div>
              </div>
              <div v-if="!isChoice && (preview?.question?.gradingRubric?.subQuestions?.length || form.gradingRubric?.subQuestions?.length)" class="subjective-preview">
                <div class="subjective-line">
                  正式评分依据：总分
                  {{ preview?.question?.gradingRubric?.totalScore ?? form.gradingRubric?.totalScore ?? 0 }}
                  / 小问
                  {{ preview?.question?.gradingRubric?.subQuestions?.length ?? form.gradingRubric?.subQuestions?.length ?? 0 }}
                </div>
                <div
                  v-for="item in (preview?.question?.gradingRubric?.subQuestions?.length ? preview.question.gradingRubric.subQuestions : form.gradingRubric?.subQuestions || [])"
                  :key="`${item.label}-${item.prompt}`"
                  class="subjective-line"
                >
                  {{ item.label }} · {{ item.questionType === 'result' ? '结果型' : '说理型' }} · {{ item.prompt }}
                </div>
              </div>
              <div v-if="!isChoice && (preview?.question?.gradingRubricDraft?.subQuestions?.length || form.gradingRubricDraft?.subQuestions?.length)" class="subjective-preview">
                <div class="subjective-line">
                  评分依据草稿：总分
                  {{ preview?.question?.gradingRubricDraft?.totalScore ?? form.gradingRubricDraft?.totalScore ?? 0 }}
                  / 小项
                  {{ preview?.question?.gradingRubricDraft?.subQuestions?.length ?? form.gradingRubricDraft?.subQuestions?.length ?? 0 }}
                </div>
                <div
                  v-for="item in (preview?.question?.gradingRubricDraft?.subQuestions?.length ? preview.question.gradingRubricDraft.subQuestions : form.gradingRubricDraft?.subQuestions || [])"
                  :key="`${item.label}-${item.prompt}-draft`"
                  class="subjective-line"
                >
                  {{ item.label }} · {{ item.questionType === 'result' ? '结果型' : '说理型' }} · {{ item.prompt }}
                </div>
              </div>
              <div class="analysis-box" v-html="renderMarkdown(form.analysis || '请填写解析')"></div>
            </div>
          </article>

          <article class="preview-card">
            <div class="row between">
              <div>
                <h3>保存信息</h3>
                <p class="muted small">查看保存位置和最近一次保存结果。</p>
              </div>
            </div>
            <div class="info-stack">
              <div class="info-line"><span>系统编号</span><strong>{{ selectedQuestionUid || '--' }}</strong></div>
              <div class="info-line"><span>保存位置</span><strong>{{ targetPath || '--' }}</strong></div>
              <div class="info-line"><span>内容状态</span><strong>{{ formatSourceSummary(sourceSummary) }}</strong></div>
            </div>

            <div v-if="migrationSummary" class="migration-card">
              <strong>{{ migrationSummary.identityChanged ? '题号已更新' : '更改已保存' }}</strong>
              <p>标签 {{ migrationSummary.tagCount || migrationSummary.tags || 0 }} · 错题 {{ migrationSummary.wrongBookCount || migrationSummary.wrongBookItems || 0 }} · 作答 {{ migrationSummary.submissionCount || migrationSummary.submissions || 0 }}</p>
              <p class="muted small">{{ migrationSummary.oldPath }} → {{ migrationSummary.newPath }}</p>
            </div>

            <textarea class="markdown-output" :value="markdownOutput" readonly rows="18"></textarea>
          </article>
        </section>

        <p v-if="successText" class="feedback success">{{ successText }}</p>
        <p v-if="errorText" class="feedback error">{{ errorText }}</p>
      </section>
    </main>
  </div>
</template>

<style scoped>
.page {
  width: min(1720px, 100%);
  margin: 0 auto;
  display: grid;
  gap: 18px;
}

.panel {
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 24px 56px rgba(15, 23, 42, 0.08);
  padding: 24px;
}

.topbar,
.filters-card,
.side-list,
.editor-card {
  backdrop-filter: blur(12px);
}

.brand {
  display: inline-flex;
  align-items: baseline;
  gap: 0.18rem;
  margin: 0;
  color: #0f172a;
  font-family: 'Fira Code', 'Courier New', Consolas, Monaco, monospace;
  font-size: 1.55rem;
  font-weight: 600;
}

.brand-number {
  color: #2563eb;
  font-weight: 800;
}

.decor {
  color: #cbd5e1;
}

.caret {
  width: 0.75em;
  height: 2px;
  margin-left: 0.08rem;
  background: #2563eb;
  border-radius: 2px;
  animation: caret-blink 1.15s steps(1, end) infinite;
}

@keyframes caret-blink {
  0%,
  46% {
    opacity: 1;
  }
  47%,
  100% {
    opacity: 0;
  }
}

.kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #2563eb;
}

.muted {
  color: #64748b;
  line-height: 1.6;
}

.small {
  font-size: 13px;
}

.row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.between {
  justify-content: space-between;
}

.wrap {
  flex-wrap: wrap;
}

.pill-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.pill,
.type-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  padding: 6px 12px;
  background: #f8fafc;
  color: #334155;
  font-size: 12px;
  font-weight: 700;
}

.type-pill {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #1d4ed8;
}

.primary-btn,
.ghost-btn,
.text-btn {
  border-radius: 999px;
  font-weight: 800;
  cursor: pointer;
}

.primary-btn {
  border: 1px solid #2563eb;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #fff;
  padding: 12px 16px;
  box-shadow: 0 12px 24px rgba(37, 99, 235, 0.22);
}

.ghost-btn,
.text-btn {
  border: 1px solid #dbe3ee;
  background: #fff;
  color: #334155;
}

.ghost-btn {
  padding: 11px 15px;
}

.text-btn {
  padding: 6px 10px;
}

.logout-btn {
  margin-left: auto;
}

.primary-btn:disabled,
.ghost-btn:disabled,
.text-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.filters-grid,
.form-grid {
  display: grid;
  gap: 14px;
}

.filters-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin: 14px 0;
}

.filters-grid .wide,
.form-grid .full {
  grid-column: 1 / -1;
}

.filters-grid label,
.form-grid label,
.answer-field {
  display: grid;
  gap: 8px;
}

label span,
.answer-field span,
.sub-section h3,
.preview-card h3,
.side-head h3 {
  color: #334155;
  font-size: 14px;
  font-weight: 800;
}

input,
select,
textarea {
  width: 100%;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  color: #0f172a;
  font: inherit;
  padding: 12px 14px;
}

input:focus,
select:focus,
textarea:focus {
  outline: none;
  border-color: #60a5fa;
  box-shadow: 0 0 0 4px rgba(96, 165, 250, 0.15);
}

.workspace {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 18px;
}

.side-list {
  display: grid;
  gap: 12px;
  align-content: start;
  max-height: 75vh;
  overflow: auto;
}

.question-card {
  display: grid;
  gap: 8px;
  text-align: left;
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
  padding: 14px;
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.question-card:hover,
.question-card.active {
  border-color: #93c5fd;
  box-shadow: 0 16px 30px rgba(37, 99, 235, 0.12);
  transform: translateY(-1px);
}

.question-card .title {
  margin: 0;
  color: #0f172a;
  font-size: 14px;
  font-weight: 700;
}

.meta-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  color: #64748b;
  font-size: 12px;
}

.meta-row.compact span {
  padding: 3px 8px;
  border-radius: 999px;
  background: #f8fafc;
}

.empty-list {
  border: 1px dashed #dbe3ee;
  border-radius: 18px;
  padding: 18px;
  color: #64748b;
  text-align: center;
}

.editor-card {
  display: grid;
  gap: 18px;
}

.section-headline h2 {
  margin: 0;
  color: #0f172a;
}

.meta-banner,
.info-stack {
  display: grid;
  gap: 10px;
  border: 1px solid #e5eaf2;
  border-radius: 18px;
  background: #fbfdff;
  padding: 14px;
}

.meta-banner {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.meta-banner div,
.info-line {
  display: grid;
  gap: 4px;
}

.meta-banner span,
.info-line span {
  color: #64748b;
  font-size: 12px;
}

.meta-banner strong,
.info-line strong {
  color: #0f172a;
  word-break: break-word;
}

.warning-card,
.migration-card {
  border-radius: 18px;
  padding: 14px 16px;
}

.warning-card {
  border: 1px solid #fdba74;
  background: #fff7ed;
  color: #9a3412;
}

.migration-card {
  border: 1px solid #bfdbfe;
  background: #eff6ff;
  color: #1d4ed8;
}

.warning-card p,
.migration-card p {
  margin: 6px 0 0;
}

.sub-section {
  display: grid;
  gap: 12px;
  border: 1px solid #e5eaf2;
  border-radius: 20px;
  background: #fbfcfe;
  padding: 16px;
}

.point-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px;
}

.point-chip {
  display: grid;
  gap: 4px;
  text-align: left;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  color: #334155;
  padding: 12px;
  cursor: pointer;
}

.point-chip.active {
  border-color: #2563eb;
  background: #eff6ff;
  color: #1d4ed8;
}

.option-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.option-card {
  display: grid;
  gap: 8px;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  padding: 12px;
}

.manual-subquestions {
  display: grid;
  gap: 10px;
  border: 1px dashed #dbe3ee;
  border-radius: 18px;
  background: #fcfdff;
  padding: 14px;
}

.manual-subquestions summary {
  cursor: pointer;
  font-weight: 800;
  color: #334155;
}

.preview-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.preview-card {
  display: grid;
  gap: 14px;
  border: 1px solid #e5eaf2;
  border-radius: 20px;
  background: #fbfdff;
  padding: 16px;
}

.preview-question {
  display: grid;
  gap: 12px;
}

.preview-question h4 {
  margin: 0;
  color: #0f172a;
}

.markdown-box,
.analysis-box,
.choice-preview-item,
.subjective-line {
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  padding: 12px;
}

.choice-preview,
.subjective-preview {
  display: grid;
  gap: 10px;
}

.choice-preview-item {
  display: grid;
  gap: 8px;
}

.choice-preview-item span {
  color: #1d4ed8;
  font-weight: 800;
}

.markdown-output {
  min-height: 320px;
  font-family: 'Fira Code', 'Courier New', Consolas, Monaco, monospace;
  font-size: 12px;
}

.feedback {
  margin: 0;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 13px;
  font-weight: 700;
}

.feedback.success {
  background: #ecfdf5;
  color: #047857;
}

.feedback.error {
  background: #fef2f2;
  color: #b91c1c;
}

@media (max-width: 1180px) {
  .workspace,
  .preview-grid,
  .option-grid,
  .meta-banner,
  .filters-grid {
    grid-template-columns: 1fr;
  }
}
</style>
