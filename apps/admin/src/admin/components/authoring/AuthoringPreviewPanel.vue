<script setup>
// 预览面板负责展示草稿会生成的最终结果，包括渲染效果、导出 Markdown
// 和源文件/数据库同步状态，不承担编辑行为。
const props = defineProps({
  previewQuestion: {
    type: Object,
    default: null
  },
  markdownOutput: {
    type: String,
    default: ''
  },
  targetPath: {
    type: String,
    default: ''
  },
  savedPath: {
    type: String,
    default: ''
  },
  sourceSummary: {
    type: Object,
    default: null
  },
  previewDirty: {
    type: Boolean,
    default: false
  },
  copySuccess: {
    type: String,
    default: ''
  },
  operationFacts: {
    type: Array,
    required: true
  },
  copyMarkdown: {
    type: Function,
    required: true
  },
  subjectLabel: {
    type: Function,
    required: true
  },
  questionTypeLabel: {
    type: Function,
    required: true
  },
  renderMarkdown: {
    type: Function,
    required: true
  },
  syncStatusTone: {
    type: Function,
    required: true
  },
  formatSyncStatus: {
    type: Function,
    required: true
  }
})
</script>

<template>
  <section class="panel card preview-card">
    <div class="row between">
      <div>
        <p class="kicker">Preview</p>
        <h2>预览与导出</h2>
        <p class="muted small">查看展示效果、保存位置和导出内容。</p>
      </div>
      <button type="button" class="ghost-btn" :disabled="!props.markdownOutput" @click="props.copyMarkdown">复制导出内容</button>
    </div>

    <p v-if="props.copySuccess" class="feedback info">{{ props.copySuccess }}</p>
    <p v-if="props.previewDirty" class="feedback warn">内容已更新，右侧预览尚未刷新，请重新生成预览。</p>

    <div class="preview-facts">
      <article v-for="fact in props.operationFacts" :key="fact.label" class="fact" :class="fact.tone">
        <span>{{ fact.label }}</span><strong>{{ fact.value }}</strong>
      </article>
    </div>

    <div class="meta">
      <div><span>保存位置</span><strong>{{ props.targetPath || '未生成' }}</strong></div>
      <div v-if="props.savedPath"><span>最近保存</span><strong>{{ props.savedPath }}</strong></div>
      <div v-if="props.previewQuestion">
        <span>题目编号</span>
        <strong>{{ props.previewQuestion.year }} / {{ props.previewQuestion.questionId }} / {{ props.subjectLabel(props.previewQuestion.subject) }}</strong>
      </div>
    </div>

    <div v-if="props.sourceSummary" class="status-row">
      <span class="status-chip" :class="props.sourceSummary.hasMarkdown ? 'success' : 'neutral'">
        {{ props.sourceSummary.hasMarkdown ? '已找到源文件' : '暂无源文件' }}
      </span>
      <span class="status-chip" :class="props.sourceSummary.hasDatabase ? 'success' : 'neutral'">
        {{ props.sourceSummary.hasDatabase ? '已发布' : '暂未发布' }}
      </span>
      <span class="status-chip" :class="props.syncStatusTone(props.sourceSummary.syncStatus)">
        {{ props.formatSyncStatus(props.sourceSummary.syncStatus) }}
      </span>
    </div>

    <template v-if="props.previewQuestion">
      <div class="panel preview-block">
        <div class="row between">
          <div>
            <h3>{{ props.previewQuestion.title }}</h3>
            <p class="muted small">知识点：{{ props.previewQuestion.pointIds.join(' / ') }}</p>
          </div>
          <span class="type-badge">{{ props.questionTypeLabel(props.previewQuestion.type) }}</span>
        </div>
        <section class="preview-section">
          <h4>题干</h4>
          <div class="markdown-content" v-html="props.renderMarkdown(props.previewQuestion.stem)"></div>
        </section>
        <section v-if="props.previewQuestion.type === 'choice'" class="preview-section">
          <h4>选项</h4>
          <div class="render-option-list">
            <article v-for="option in props.previewQuestion.options" :key="option.key" class="render-option">
              <span class="option-key">{{ option.key }}</span>
              <div class="markdown-content" v-html="props.renderMarkdown(option.text)"></div>
            </article>
          </div>
          <p class="muted small">答案：{{ props.previewQuestion.answer }}</p>
        </section>
        <section v-else-if="props.previewQuestion.subQuestions.length" class="preview-section">
          <h4>小问列表</h4>
          <ul class="sub-list"><li v-for="item in props.previewQuestion.subQuestions" :key="item.id">{{ item.stem }}</li></ul>
        </section>
        <section
          v-if="props.previewQuestion.type === 'subjective' && props.previewQuestion.gradingRubric?.subQuestions?.length"
          class="preview-section"
        >
          <h4>正式评分依据摘要</h4>
          <p class="muted small">
            总分 {{ props.previewQuestion.gradingRubric.totalScore }} ·
            {{ props.previewQuestion.gradingRubric.subQuestions.length }} 个评分小问
          </p>
          <ul class="sub-list">
            <li v-for="item in props.previewQuestion.gradingRubric.subQuestions" :key="`${item.label}-${item.prompt}`">
              {{ item.label }} · {{ item.questionType === 'result' ? '结果型' : '说理型' }} · {{ item.prompt }}
            </li>
          </ul>
        </section>
        <section
          v-if="props.previewQuestion.type === 'subjective' && props.previewQuestion.gradingRubricDraft?.subQuestions?.length"
          class="preview-section"
        >
          <h4>评分依据草稿摘要</h4>
          <p class="muted small">
            总分 {{ props.previewQuestion.gradingRubricDraft.totalScore }} ·
            {{ props.previewQuestion.gradingRubricDraft.subQuestions.length }} 个评分小项
          </p>
          <ul class="sub-list">
            <li v-for="item in props.previewQuestion.gradingRubricDraft.subQuestions" :key="`${item.label}-${item.prompt}-draft`">
              {{ item.label }} · {{ item.questionType === 'result' ? '结果型' : '说理型' }} · {{ item.prompt }}
            </li>
          </ul>
        </section>
        <section class="preview-section">
          <h4>解析</h4>
          <div class="markdown-content" v-html="props.renderMarkdown(props.previewQuestion.analysis)"></div>
        </section>
      </div>

      <div class="panel preview-block">
        <div class="row between">
          <h3>导出内容</h3>
          <span class="muted small">可直接保存到题库目录或用于发布</span>
        </div>
        <pre>{{ props.markdownOutput }}</pre>
      </div>
    </template>

    <div v-else class="empty">填写左侧内容后，点击“生成预览”查看效果。</div>
  </section>
</template>

<style scoped>
.panel,.card{padding:22px}.row,.between{display:flex;gap:12px}.between{justify-content:space-between;align-items:flex-start}.row{align-items:center}
.kicker{margin:0 0 6px;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:#2563eb}
.muted,.small,.fact span,.meta span{color:#64748b}.small{font-size:13px}
.ghost-btn{cursor:pointer;border:1px solid #dbe3ee;border-radius:999px;background:#fff;color:#334155;padding:10px 16px;font-size:13px;font-weight:800;transition:all .18s ease}.ghost-btn:hover{transform:translateY(-1px)}.ghost-btn:disabled{opacity:.6;cursor:not-allowed;transform:none}
.feedback{margin:14px 0 0;border-radius:14px;padding:12px 14px;font-size:13px}.feedback.info{background:#eff6ff;color:#1d4ed8}.feedback.warn{background:#fffbeb;color:#b45309}
.preview-facts{display:grid;gap:12px;margin-top:14px}.fact,.preview-block,.meta,.render-option{border:1px solid #e5edf7;border-radius:18px;background:#fcfdff}.fact,.preview-block{padding:16px}.fact span,.meta span{font-size:12px;font-weight:700}.fact strong,.meta strong{display:block;margin-top:6px;color:#0f172a;line-height:1.6}
.fact.success,.status-chip.success{background:#dcfce7;border-color:#bbf7d0;color:#166534}.fact.warn,.status-chip.warn{background:#ffedd5;border-color:#fdba74;color:#c2410c}.fact.info,.status-chip.info{background:#dbeafe;border-color:#bfdbfe;color:#1d4ed8}.fact.neutral,.status-chip.neutral{background:#f1f5f9;color:#475569}
.meta{display:grid;gap:12px;margin-top:16px;padding:16px}.status-row{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}.status-chip{display:inline-flex;align-items:center;border-radius:999px;padding:8px 12px;font-size:12px;font-weight:800}
.preview-block{margin-top:18px}.type-badge{border-radius:999px;padding:6px 10px;background:#e2e8f0;color:#334155;font-size:12px;font-weight:800}.preview-section+.preview-section{margin-top:18px}.render-option-list{display:grid;gap:10px}.render-option{display:flex;gap:10px;padding:12px;background:#fff}.option-key{width:28px;height:28px;flex-shrink:0;border-radius:999px;background:#dbeafe;color:#1d4ed8;display:inline-flex;align-items:center;justify-content:center;font-size:13px;font-weight:800}.sub-list{margin:0;padding-left:18px;color:#334155;line-height:1.7}
.markdown-content :deep(pre){margin:.45rem 0;padding:.7rem .8rem;border-radius:12px;background:#0f172a;overflow-x:auto}.markdown-content :deep(pre code){color:#e2e8f0}.markdown-content :deep(code:not(pre code)){background:#e2e8f0;border-radius:6px;padding:.08rem .32rem}.markdown-content :deep(img){max-width:100%;border-radius:12px}
.preview-block pre{margin:12px 0 0;max-height:420px;overflow:auto;border-radius:16px;background:#0f172a;color:#e2e8f0;padding:18px;white-space:pre-wrap;word-break:break-word}.empty{min-height:320px;display:grid;place-items:center;text-align:center;color:#64748b;border:1px dashed #cbd5e1;border-radius:20px;background:#f8fafc;margin-top:18px}
@media (max-width:860px){.row,.between{flex-direction:column;align-items:flex-start}.preview-facts{grid-template-columns:1fr}}
</style>
