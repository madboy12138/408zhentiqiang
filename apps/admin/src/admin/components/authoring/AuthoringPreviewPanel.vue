<script setup>
import { ref, watch } from 'vue'
import { BLANK_RUBRIC_TEMPLATE_KEY } from '../../utils/gradingRubric'

const props = defineProps({
  previewModel: { type: Object, required: true },
  draftModel: { type: Object, required: true },
  renderMarkdown: {
    type: Function,
    required: true
  }
})

const activeView = ref('preview')
function isChoiceQuestion(question) {
  return ['single_choice', 'multiple_choice'].includes(String(question?.answerType || '').trim())
}

function isEssayQuestion(question) {
  return String(question?.questionType || '').trim() === 'essay'
}

function isBlankQuestion(question) {
  return (
    String(question?.questionType || '').trim() === 'blank' ||
    String(question?.answerType || '').trim() === 'formula_text' ||
    String(question?.gradingRubric?.templateKey || '').trim() === BLANK_RUBRIC_TEMPLATE_KEY ||
    String(question?.gradingRubricDraft?.templateKey || '').trim() === BLANK_RUBRIC_TEMPLATE_KEY
  )
}

function essayDimensionCount(rubric) {
  return Array.isArray(rubric?.extension?.dimensions) ? rubric.extension.dimensions.length : 0
}

function essayStyleNoteCount(rubric) {
  return Array.isArray(rubric?.extension?.styleNotes) ? rubric.extension.styleNotes.length : 0
}

function essayOutlineCount(rubric) {
  return Array.isArray(rubric?.extension?.outline?.expectedSections) ? rubric.extension.outline.expectedSections.length : 0
}

function wrapFormula(value) {
  const text = String(value || '').trim()
  return text ? props.renderMarkdown(`$$${text}$$`) : '<p class="blank-empty">未填写</p>'
}

function blankAliases(rubric) {
  return Array.isArray(rubric?.extension?.acceptedAliases)
    ? rubric.extension.acceptedAliases.filter((item) => String(item || '').trim())
    : []
}

function blankNotes(rubric) {
  return String(rubric?.extension?.gradingNotes || '').trim()
}

function hasBlankPreview(rubric) {
  return Boolean(
    String(rubric?.extension?.correctAnswer || '').trim() ||
      blankAliases(rubric).length ||
      blankNotes(rubric)
  )
}

watch(
  () => props.previewModel.markdownOutput,
  (nextMarkdown) => {
    if (!nextMarkdown && activeView.value === 'export') {
      activeView.value = 'preview'
    }
  }
)
</script>

<template>
  <section class="panel preview-card">
    <div class="preview-head">
      <div>
        <p class="kicker">Preview</p>
        <h2>预览与导出</h2>
      </div>
    </div>

    <div class="preview-summary" :class="{ complete: props.previewModel.readinessSummary.isComplete }">
      <span class="summary-pill">
        {{ props.previewModel.readinessSummary.completedCount }}/{{ props.previewModel.readinessSummary.totalCount }}
      </span>
      <p class="summary-text">{{ props.previewModel.readinessSummary.summaryText }}</p>
    </div>

    <div class="preview-toolbar">
      <div class="tab-list" role="tablist" aria-label="预览与导出切换">
        <button type="button" class="tab-btn" role="tab" :class="{ active: activeView === 'preview' }"
          :aria-selected="activeView === 'preview'" @click="activeView = 'preview'">
          预览
        </button>
        <button type="button" class="tab-btn" role="tab" :class="{ active: activeView === 'export' }"
          :aria-selected="activeView === 'export'" :disabled="!props.previewModel.markdownOutput" @click="activeView = 'export'">
          导出
        </button>
      </div>
      <div class="preview-toolbar-actions">
        <button type="button" class="ghost-btn strong" :disabled="props.previewModel.previewActionDisabled"
          @click="props.previewModel.runPreviewAction">
          {{ props.previewModel.previewActionLabel }}
        </button>
        <button v-if="activeView === 'export'" type="button" class="ghost-btn" :disabled="!props.previewModel.markdownOutput"
          @click="props.previewModel.copyMarkdown">
          复制导出内容
        </button>
      </div>
    </div>

    <p v-if="props.previewModel.copySuccess" class="feedback info">{{ props.previewModel.copySuccess }}</p>
    <p v-if="props.previewModel.previewDirty" class="feedback warn">内容已更新，右侧预览尚未刷新，请重新生成预览。</p>

    <div class="preview-stage">
      <template v-if="props.previewModel.previewQuestion">
        <div v-if="activeView === 'preview'" class="preview-scroll preview-mode" role="tabpanel">
          <div class="preview-paper-frame">
            <div class="panel preview-block preview-paper">
              <div class="preview-block-head">
                <div>
                  <h3>{{ props.previewModel.previewQuestion.title }}</h3>
                  <p class="muted small">
                    {{ props.previewModel.previewQuestion.examCode }} / {{ props.previewModel.previewQuestion.year }} / {{ props.previewModel.previewQuestion.questionId }} / {{
                      props.draftModel.sectionLabel(props.previewModel.previewQuestion.examCode, props.previewModel.previewQuestion.section) }}
                  </p>
                  <p class="muted small">
                    {{ props.draftModel.questionTypeLabel(props.previewModel.previewQuestion.examCode, props.previewModel.previewQuestion.questionType) }} / {{ props.draftModel.answerTypeLabel(props.previewModel.previewQuestion.answerType) }} / {{ props.previewModel.previewQuestion.score }} 分
                  </p>
                  <p class="muted small">知识点：{{ props.previewModel.previewQuestion.pointIds.join(' / ') }}</p>
                </div>
                <span class="type-badge">{{ props.draftModel.questionTypeLabel(props.previewModel.previewQuestion.examCode, props.previewModel.previewQuestion.questionType) }}</span>
              </div>
              <section class="preview-section">
                <h4>题干</h4>
                <div class="markdown-content" v-html="props.renderMarkdown(props.previewModel.previewQuestion.stem)"></div>
              </section>
              <section v-if="isChoiceQuestion(props.previewModel.previewQuestion)" class="preview-section">
                <h4>选项</h4>
                <div class="render-option-list">
                  <article v-for="option in props.previewModel.previewQuestion.options" :key="option.key" class="render-option">
                    <span class="option-key">{{ option.key }}</span>
                    <div class="markdown-content" v-html="props.renderMarkdown(option.text)"></div>
                  </article>
                </div>
                <p class="muted small">答案：{{ props.previewModel.previewQuestion.answer }}</p>
              </section>
              <section v-else-if="isBlankQuestion(props.previewModel.previewQuestion)" class="preview-section">
                <h4>填空判分配置</h4>
                <div class="blank-preview-grid">
                  <article
                    v-if="hasBlankPreview(props.previewModel.previewQuestion.gradingRubric)"
                    class="blank-preview-card"
                  >
                    <strong>正式版</strong>
                    <div class="blank-preview-block">
                      <span>标准答案</span>
                      <div class="markdown-content" v-html="wrapFormula(props.previewModel.previewQuestion.gradingRubric?.extension?.correctAnswer)"></div>
                    </div>
                    <div class="blank-preview-block">
                      <span>等价答案</span>
                      <ul v-if="blankAliases(props.previewModel.previewQuestion.gradingRubric).length" class="sub-list">
                        <li
                          v-for="item in blankAliases(props.previewModel.previewQuestion.gradingRubric)"
                          :key="`published-${item}`"
                          class="markdown-content"
                          v-html="wrapFormula(item)"
                        ></li>
                      </ul>
                      <p v-else class="blank-empty">未填写</p>
                    </div>
                    <div class="blank-preview-block">
                      <span>判分说明</span>
                      <p class="muted small">{{ blankNotes(props.previewModel.previewQuestion.gradingRubric) || '未填写' }}</p>
                    </div>
                  </article>
                  <article
                    v-if="hasBlankPreview(props.previewModel.previewQuestion.gradingRubricDraft)"
                    class="blank-preview-card"
                  >
                    <strong>草稿</strong>
                    <div class="blank-preview-block">
                      <span>标准答案</span>
                      <div class="markdown-content" v-html="wrapFormula(props.previewModel.previewQuestion.gradingRubricDraft?.extension?.correctAnswer)"></div>
                    </div>
                    <div class="blank-preview-block">
                      <span>等价答案</span>
                      <ul v-if="blankAliases(props.previewModel.previewQuestion.gradingRubricDraft).length" class="sub-list">
                        <li
                          v-for="item in blankAliases(props.previewModel.previewQuestion.gradingRubricDraft)"
                          :key="`draft-${item}`"
                          class="markdown-content"
                          v-html="wrapFormula(item)"
                        ></li>
                      </ul>
                      <p v-else class="blank-empty">未填写</p>
                    </div>
                    <div class="blank-preview-block">
                      <span>判分说明</span>
                      <p class="muted small">{{ blankNotes(props.previewModel.previewQuestion.gradingRubricDraft) || '未填写' }}</p>
                    </div>
                  </article>
                </div>
                <p
                  v-if="!hasBlankPreview(props.previewModel.previewQuestion.gradingRubric) && !hasBlankPreview(props.previewModel.previewQuestion.gradingRubricDraft)"
                  class="muted small"
                >
                  尚未填写标准答案。
                </p>
              </section>
              <section v-else-if="props.previewModel.previewQuestion.subQuestions.length" class="preview-section">
                <h4>小问列表</h4>
                <ul class="sub-list">
                  <li v-for="item in props.previewModel.previewQuestion.subQuestions" :key="item.id">{{ item.stem }}</li>
                </ul>
              </section>
              <section
                v-if="!isChoiceQuestion(props.previewModel.previewQuestion) && !isBlankQuestion(props.previewModel.previewQuestion) && props.previewModel.previewQuestion.gradingRubric?.subQuestions?.length"
                class="preview-section">
                <h4>正式评分依据摘要</h4>
                <p class="muted small">
                  总分 {{ props.previewModel.previewQuestion.gradingRubric.totalScore }} ·
                  {{ isEssayQuestion(props.previewModel.previewQuestion)
                    ? `${essayDimensionCount(props.previewModel.previewQuestion.gradingRubric) || props.previewModel.previewQuestion.gradingRubric.subQuestions.length} 个评分维度`
                    : `${props.previewModel.previewQuestion.gradingRubric.subQuestions.length} 个评分小问` }}
                </p>
                <ul class="sub-list">
                  <li v-for="item in props.previewModel.previewQuestion.gradingRubric.subQuestions"
                    :key="`${item.label}-${item.prompt}`">
                    {{ item.label }} · {{ item.maxScore }} 分 · {{ item.prompt }}
                  </li>
                </ul>
                <p v-if="isEssayQuestion(props.previewModel.previewQuestion)" class="muted small">
                  styleNotes {{ essayStyleNoteCount(props.previewModel.previewQuestion.gradingRubric) }} 条 ·
                  outline {{ essayOutlineCount(props.previewModel.previewQuestion.gradingRubric) }} 项
                </p>
              </section>
              <section
                v-if="!isChoiceQuestion(props.previewModel.previewQuestion) && !isBlankQuestion(props.previewModel.previewQuestion) && props.previewModel.previewQuestion.gradingRubricDraft?.subQuestions?.length"
                class="preview-section">
                <h4>评分依据草稿摘要</h4>
                <p class="muted small">
                  总分 {{ props.previewModel.previewQuestion.gradingRubricDraft.totalScore }} ·
                  {{ isEssayQuestion(props.previewModel.previewQuestion)
                    ? `${essayDimensionCount(props.previewModel.previewQuestion.gradingRubricDraft) || props.previewModel.previewQuestion.gradingRubricDraft.subQuestions.length} 个评分维度`
                    : `${props.previewModel.previewQuestion.gradingRubricDraft.subQuestions.length} 个评分小项` }}
                </p>
                <ul class="sub-list">
                  <li v-for="item in props.previewModel.previewQuestion.gradingRubricDraft.subQuestions"
                    :key="`${item.label}-${item.prompt}-draft`">
                    {{ item.label }} · {{ item.maxScore }} 分 · {{ item.prompt }}
                  </li>
                </ul>
                <p v-if="isEssayQuestion(props.previewModel.previewQuestion)" class="muted small">
                  styleNotes {{ essayStyleNoteCount(props.previewModel.previewQuestion.gradingRubricDraft) }} 条 ·
                  outline {{ essayOutlineCount(props.previewModel.previewQuestion.gradingRubricDraft) }} 项
                </p>
              </section>
              <section class="preview-section">
                <h4>解析</h4>
                <div class="markdown-content" v-html="props.renderMarkdown(props.previewModel.previewQuestion.analysis)"></div>
              </section>
            </div>
          </div>
        </div>

        <div v-else class="preview-scroll" role="tabpanel">
          <div class="panel preview-block export-block">
            <div class="preview-block-head">
              <h3>导出内容</h3>
              <span class="muted small">默认折叠为二级视图，减少录入期的视觉噪音</span>
            </div>
            <pre>{{ props.previewModel.markdownOutput }}</pre>
          </div>
        </div>
      </template>

      <div v-else class="empty">填写左侧内容后，点击上方“生成预览”查看最终效果。</div>
    </div>
  </section>
</template>

<style scoped>
.panel {
  padding: 20px;
  border: 1px solid rgba(148, 163, 184, .18);
  border-radius: 24px;
  background: rgba(255, 255, 255, .9)
}

.kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: #2563eb
}

.preview-card {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 18px;
  overflow: hidden
}

.preview-head h2 {
  margin: 0;
  font-size: 28px;
  line-height: 1.1
}

.muted,
.small {
  color: #64748b
}

.small {
  font-size: 13px
}

.ghost-btn {
  cursor: pointer;
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: #fff;
  color: #334155;
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 800;
  transition: all .18s ease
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
  transform: none
}

.preview-summary {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 16px;
  background: #f8fafc;
  border: 1px solid rgba(219, 227, 238, .95)
}

.preview-summary.complete {
  background: #effcf3;
  border-color: #bbf7d0
}

.summary-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 54px;
  padding: 7px 12px;
  border-radius: 999px;
  background: #dbeafe;
  color: #1d4ed8;
  font-size: 12px;
  font-weight: 800
}

.preview-summary.complete .summary-pill {
  background: #dcfce7;
  color: #166534
}

.summary-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
  color: #475569
}

.preview-toolbar {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
  margin-top: 12px
}

.preview-toolbar-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end
}

.tab-list {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: #f8fafc
}

.tab-btn {
  border: none;
  background: transparent;
  color: #64748b;
  padding: 8px 13px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 800;
  cursor: pointer;
  transition: all .18s ease
}

.tab-btn.active {
  background: #eff6ff;
  color: #1d4ed8;
  box-shadow: 0 10px 18px rgba(37, 99, 235, .12)
}

.tab-btn:disabled {
  opacity: .45;
  cursor: not-allowed;
  box-shadow: none
}

.feedback {
  margin: 10px 0 0;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 13px
}

.feedback.info {
  background: #eff6ff;
  color: #1d4ed8
}

.feedback.warn {
  background: #fffbeb;
  color: #b45309
}

.preview-head,
.preview-block-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start
}

.preview-stage {
  margin-top: 12px;
  min-height: 0;
  display: grid;
  flex: 1 1 auto;
  overflow: hidden
}

.preview-scroll {
  min-height: 0;
  overflow-y: auto;
  padding-right: 6px;
  padding-bottom: 24px;
  display: grid;
  gap: 14px;
  align-content: start;
  scrollbar-gutter: stable
}

.preview-scroll.preview-mode {
  justify-items: center
}

.preview-paper-frame {
  width: min(100%, 620px);
  padding: 20px;
  border-radius: 32px;
  background: linear-gradient(180deg, #f8fbff 0%, #eef4fb 100%);
  border: 1px solid rgba(219, 227, 238, .94);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, .85), 0 18px 36px rgba(15, 23, 42, .08)
}

.preview-block,
.render-option {
  border: 1px solid #e5edf7;
  border-radius: 18px;
  background: #fcfdff
}

.preview-block {
  padding: 16px
}

.preview-paper {
  width: 100%;
  border-radius: 24px;
  background: #fff;
  box-shadow: 0 16px 30px rgba(15, 23, 42, .08)
}

.preview-block.export-block {
  width: 100%
}

.preview-block h3 {
  margin: 0
}

.type-badge {
  border-radius: 999px;
  padding: 6px 10px;
  background: #e2e8f0;
  color: #334155;
  font-size: 12px;
  font-weight: 800
}

.preview-section+.preview-section {
  margin-top: 18px
}

.render-option-list {
  display: grid;
  gap: 10px
}

.blank-preview-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(2, minmax(0, 1fr))
}

.blank-preview-card {
  display: grid;
  gap: 12px;
  padding: 14px;
  border: 1px solid #e5edf7;
  border-radius: 18px;
  background: #fcfdff
}

.blank-preview-card strong,
.blank-preview-block span {
  color: #334155
}

.blank-preview-block {
  display: grid;
  gap: 8px
}

.blank-empty {
  margin: 0;
  color: #64748b
}

.render-option {
  display: flex;
  gap: 10px;
  padding: 12px;
  background: #fff
}

.option-key {
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border-radius: 999px;
  background: #dbeafe;
  color: #1d4ed8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 800
}

.sub-list {
  margin: 0;
  padding-left: 18px;
  color: #334155;
  line-height: 1.7
}

.markdown-content :deep(pre) {
  margin: .45rem 0;
  padding: .7rem .8rem;
  border-radius: 12px;
  background: #0f172a;
  overflow-x: auto
}

.markdown-content :deep(pre code) {
  color: #e2e8f0
}

.markdown-content :deep(code:not(pre code)) {
  background: #e2e8f0;
  border-radius: 6px;
  padding: .08rem .32rem
}

.markdown-content :deep(img) {
  max-width: 100%;
  border-radius: 12px
}

.preview-block pre {
  margin: 12px 0 0;
  overflow: auto;
  border-radius: 16px;
  background: #0f172a;
  color: #e2e8f0;
  padding: 18px;
  white-space: pre-wrap;
  word-break: break-word
}

.empty {
  min-height: 220px;
  display: grid;
  place-items: center;
  text-align: center;
  color: #64748b;
  border: 1px dashed #cbd5e1;
  border-radius: 20px;
  background: #f8fafc
}

.preview-scroll::-webkit-scrollbar {
  width: 10px
}

.preview-scroll::-webkit-scrollbar-track {
  background: transparent
}

.preview-scroll::-webkit-scrollbar-thumb {
  border: 2px solid transparent;
  border-radius: 999px;
  background: rgba(148, 163, 184, .38);
  background-clip: padding-box
}

@media (max-width:860px) {

  .preview-head,
  .preview-block-head,
  .preview-toolbar,
  .preview-summary,
  .preview-toolbar-actions {
    flex-direction: column;
    align-items: flex-start
  }

  .preview-card {
    min-height: 0;
    padding: 16px
  }

  .preview-head h2 {
    font-size: 24px
  }

  .preview-scroll {
    padding-right: 0;
    padding-bottom: 20px
  }

  .preview-paper-frame {
    width: 100%;
    padding: 14px
  }

  .blank-preview-grid {
    grid-template-columns: 1fr
  }
}
</style>
