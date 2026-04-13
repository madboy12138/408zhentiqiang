<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  buildGuideTargetLabel,
  formatGuideLoadedFrom,
  formatGuideSyncStatus,
  syncGuideStatusTone
} from './utils/guideAuthoring'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { useAdminGuidesStore } from '../stores/admin/useAdminGuidesStore'

const route = useRoute()
const router = useRouter()
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const contentImageInputRef = ref(null)
const contentTextareaRef = ref(null)
const {
  examOptions,
  activeExamCode,
  hasSelectedExam,
  form,
  loadingAction,
  loadingExisting,
  uploadingImage,
  errorText,
  successText,
  copySuccess,
  previewGuide,
  previewDirty,
  heroMetrics,
  operationFacts,
  markdownOutput,
  targetPath,
  savedPath,
  sourceSummary,
  sectionOptions,
  chapterOptions,
  pointOptions,
  loadExisting,
  runAction,
  copyMarkdown,
  rememberContentSelection,
  uploadContentImage,
  resetForm
} = useAdminGuidesStore()

function handleExamChange(event) {
  const nextExamCode = String(event?.target?.value || '').trim()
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

function openContentImagePicker() {
  contentImageInputRef.value?.click()
}

async function handleContentImageSelected(event) {
  const file = event?.target?.files?.[0]
  await uploadContentImage(file)
  if (event?.target) {
    event.target.value = ''
  }
}

onMounted(async () => {
  await ensureMarkdownRuntime()
})
</script>

<template>
  <div class="page">
    <section class="panel hero">
      <div>
        <p class="kicker">Guide Authoring</p>
        <h2>录入知识点讲解</h2>
        <p class="muted">支持分册、章节、考点三级文档，正文直接以 Markdown 长文方式维护。</p>
      </div>
      <div class="metric-grid">
        <article v-for="metric in heroMetrics" :key="metric.label" class="metric">
          <span>{{ metric.label }}</span>
          <strong>{{ metric.value }}</strong>
        </article>
      </div>
    </section>

    <main class="workspace">
      <section class="panel card editor-card">
        <div class="row between">
          <div>
            <p class="kicker">Editor</p>
            <h2>编辑讲解内容</h2>
            <p class="muted small">目标节点、摘要和正文都在左侧完成，右侧承接预览与导出。</p>
          </div>
        </div>

        <section class="section">
          <div class="section-head">
            <h3>目标节点</h3>
            <span>{{ buildGuideTargetLabel(form) }}</span>
          </div>

          <div class="form-grid">
            <label>
              <span>考试</span>
              <select :value="activeExamCode || ''" @change="handleExamChange">
                <option value="">请选择考试</option>
                <option v-for="option in examOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </label>
            <label>
              <span>层级</span>
              <select v-model="form.kind" :disabled="!hasSelectedExam">
                <option value="subject">分册总览</option>
                <option value="chapter">章节导读</option>
                <option value="point">考点讲解</option>
              </select>
            </label>

            <label>
              <span>分册</span>
              <select v-model="form.section" :disabled="!hasSelectedExam">
                <option v-for="option in sectionOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </label>

            <label v-if="form.kind !== 'subject'">
              <span>章节</span>
              <select v-model="form.chapterNumber" :disabled="!hasSelectedExam || !chapterOptions.length">
                <option v-for="chapter in chapterOptions" :key="chapter.id" :value="chapter.chapterNumber">
                  {{ chapter.displayName || chapter.name }}
                </option>
              </select>
            </label>

            <label v-if="form.kind === 'point'" class="full">
              <span>考点</span>
              <select v-model="form.pointId" :disabled="!hasSelectedExam || !pointOptions.length">
                <option v-for="point in pointOptions" :key="point.id" :value="point.id">
                  {{ point.displayLabel || `${point.id} ${point.name}` }}
                </option>
              </select>
            </label>

            <label class="full">
              <span>标题</span>
              <input v-model="form.title" type="text" placeholder="例如：算法复杂度分析 / 进程管理导读" />
            </label>

            <label class="full">
              <span>摘要</span>
              <textarea v-model="form.summary" rows="3" placeholder="用于讲解页顶部导语、列表摘要和工作台快速识别。"></textarea>
            </label>
          </div>
        </section>

        <section class="section">
          <div class="section-head">
            <h3>Markdown 正文</h3>
            <div class="row wrap section-actions">
              <span>支持标题、列表、公式、代码块与图片</span>
              <button type="button" class="ghost-btn" :disabled="uploadingImage" @click="openContentImagePicker">
                {{ uploadingImage ? '上传中...' : '上传配图' }}
              </button>
            </div>
          </div>
          <input :ref="contentImageInputRef" class="sr-only" type="file"
            accept="image/png,image/jpeg,image/webp,image/gif" @change="handleContentImageSelected" />
          <p class="muted small field-helper">
            配图会保存到 <code>assets/guide-assets/{{ form.examCode }}/{{ form.section }}/{{ form.kind }}/...</code>，并自动生成 Markdown 图片语法。
          </p>
          <label class="full">
            <span>正文内容</span>
            <textarea :ref="contentTextareaRef" v-model="form.contentMarkdown" rows="18"
              placeholder="请直接输入教辅式 Markdown 长文。" @focus="rememberContentSelection" @click="rememberContentSelection"
              @keyup="rememberContentSelection" @select="rememberContentSelection"></textarea>
          </label>
        </section>

        <div class="toolbar">
          <div class="row wrap">
            <button type="button" class="ghost-btn strong" :disabled="loadingExisting || !hasSelectedExam" @click="loadExisting">
              {{ loadingExisting ? '读取中...' : '读取已有' }}
            </button>
            <button type="button" class="ghost-btn" @click="resetForm">清空重置</button>
          </div>
          <div class="row wrap">
            <label class="row checkbox-row"><input v-model="form.overwrite"
                type="checkbox" /><span>覆盖同名源文件</span></label>
            <button type="button" class="ghost-btn" :disabled="loadingAction !== '' || !hasSelectedExam" @click="runAction('preview')">
              {{ loadingAction === 'preview' ? '生成中...' : '生成预览' }}
            </button>
            <button type="button" class="ghost-btn strong" :disabled="loadingAction !== '' || !hasSelectedExam" @click="runAction('save')">
              {{ loadingAction === 'save' ? '保存中...' : '保存源文件' }}
            </button>
            <button type="button" class="primary-btn" :disabled="loadingAction !== '' || !hasSelectedExam" @click="runAction('publish')">
              {{ loadingAction === 'publish' ? '发布中...' : '发布讲解' }}
            </button>
          </div>
        </div>

        <p v-if="!hasSelectedExam" class="feedback warn">请选择考试</p>
        <p v-if="errorText" class="feedback error">{{ errorText }}</p>
        <p v-if="successText" class="feedback success">{{ successText }}</p>
      </section>

      <section class="panel card preview-card">
        <div class="row between">
          <div>
            <p class="kicker">Preview</p>
            <h2>预览与导出</h2>
            <p class="muted small">右侧展示阅读效果、源文件路径和发布同步状态。</p>
          </div>
          <button type="button" class="ghost-btn" :disabled="!markdownOutput" @click="copyMarkdown">复制导出内容</button>
        </div>

        <p v-if="copySuccess" class="feedback info">{{ copySuccess }}</p>
        <p v-if="previewDirty" class="feedback warn">内容已更新，右侧预览尚未刷新，请重新生成预览。</p>

        <div class="preview-facts">
          <article v-for="fact in operationFacts" :key="fact.label" class="fact" :class="fact.tone">
            <span>{{ fact.label }}</span>
            <strong>{{ fact.value }}</strong>
          </article>
        </div>

        <div class="meta">
          <div><span>保存位置</span><strong>{{ targetPath || '未生成' }}</strong></div>
          <div v-if="savedPath"><span>最近保存</span><strong>{{ savedPath }}</strong></div>
          <div><span>当前目标</span><strong>{{ buildGuideTargetLabel(form) }}</strong></div>
        </div>

        <div v-if="sourceSummary" class="status-row">
          <span class="status-chip" :class="sourceSummary.hasMarkdown ? 'success' : 'neutral'">
            {{ sourceSummary.hasMarkdown ? '已找到源文件' : '暂无源文件' }}
          </span>
          <span class="status-chip" :class="sourceSummary.hasDatabase ? 'success' : 'neutral'">
            {{ sourceSummary.hasDatabase ? '已发布' : '暂未发布' }}
          </span>
          <span class="status-chip" :class="syncGuideStatusTone(sourceSummary.syncStatus)">
            {{ formatGuideSyncStatus(sourceSummary.syncStatus) }}
          </span>
          <span class="status-chip neutral">来源：{{ formatGuideLoadedFrom(sourceSummary.loadedFrom) }}</span>
        </div>

        <template v-if="previewGuide">
          <div class="panel preview-block article-block">
            <div class="row between">
              <div>
                <h3>{{ previewGuide.title }}</h3>
                <p class="muted small">{{ previewGuide.summary || '暂无摘要' }}</p>
              </div>
              <span class="type-badge">{{ previewGuide.kind }}</span>
            </div>
            <article class="guide-preview prose prose-slate max-w-none markdown-content"
              v-html="renderMarkdown(previewGuide.contentMarkdown)"></article>
          </div>

          <div class="panel preview-block">
            <div class="row between">
              <h3>导出内容</h3>
              <span class="muted small">front matter + Markdown 正文</span>
            </div>
            <pre>{{ markdownOutput }}</pre>
          </div>
        </template>

        <div v-else class="empty">选择目标节点并填写正文后，点击“生成预览”查看最终效果。</div>
      </section>
    </main>
  </div>
</template>

<style scoped>
:global(body) {
  background: radial-gradient(circle at top left, rgba(59, 130, 246, .12), transparent 22%), radial-gradient(circle at top right, rgba(14, 165, 233, .12), transparent 22%), linear-gradient(180deg, #f8fbff 0%, #eef4fb 100%)
}

.page {
  width: min(1720px, 100%);
  margin: 0 auto;
  color: #1e293b
}

.panel {
  border: 1px solid rgba(148, 163, 184, .2);
  border-radius: 24px;
  background: rgba(255, 255, 255, .88);
  box-shadow: 0 20px 48px rgba(15, 23, 42, .08);
  backdrop-filter: blur(12px)
}

.hero,
.card {
  padding: 22px
}

.hero {
  margin-bottom: 18px
}

.row,
.between {
  display: flex;
  gap: 12px
}

.between {
  justify-content: space-between;
  align-items: flex-start
}

.row {
  align-items: center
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

.hero {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(260px, .9fr);
  gap: 18px
}

.metric-grid,
.preview-facts {
  display: grid;
  gap: 12px
}

.metric-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr))
}

.metric,
.fact,
.preview-block,
.meta {
  border: 1px solid #e5edf7;
  border-radius: 18px;
  background: #fcfdff;
  padding: 16px
}

.metric span,
.fact span,
.meta span,
label span {
  font-size: 12px;
  font-weight: 700;
  color: #64748b
}

.metric strong,
.fact strong,
.meta strong {
  display: block;
  margin-top: 6px;
  color: #0f172a;
  line-height: 1.6
}

.kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: #2563eb
}

.workspace,
.form-grid {
  display: grid;
  gap: 18px
}

.workspace {
  grid-template-columns: minmax(0, 1.05fr) minmax(360px, .95fr)
}

.editor-card,
.preview-card {
  align-self: start
}

.form-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin-top: 12px
}

.full {
  grid-column: 1/-1
}

label {
  display: grid;
  gap: 8px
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
  transition: border-color .2s ease, box-shadow .2s ease
}

textarea {
  resize: vertical;
  min-height: 96px
}

input:focus,
select:focus,
textarea:focus {
  outline: none;
  border-color: #60a5fa;
  box-shadow: 0 0 0 4px rgba(96, 165, 250, .15)
}

.ghost-btn,
.primary-btn {
  cursor: pointer;
  transition: all .18s ease;
  border-radius: 999px;
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 800
}

.ghost-btn {
  border: 1px solid #dbe3ee;
  background: #fff;
  color: #334155
}

.ghost-btn.strong {
  border-color: #93c5fd;
  background: #eff6ff;
  color: #1d4ed8
}

.primary-btn {
  border: 1px solid #2563eb;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #fff;
  box-shadow: 0 12px 24px rgba(37, 99, 235, .22)
}

.ghost-btn:hover,
.primary-btn:hover {
  transform: translateY(-1px)
}

.ghost-btn:disabled,
.primary-btn:disabled {
  opacity: .6;
  cursor: not-allowed;
  transform: none;
  box-shadow: none
}

.section+.section {
  margin-top: 16px
}

.section-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
  margin-bottom: 12px
}

.section-actions {
  justify-content: flex-end
}

.field-helper {
  margin: 0 0 12px
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0
}

.toolbar {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
  margin-top: 18px
}

.checkbox-row {
  gap: 8px
}

.feedback {
  margin: 14px 0 0;
  border-radius: 14px;
  padding: 12px 14px;
  font-size: 13px
}

.feedback.error {
  background: #fef2f2;
  color: #b91c1c
}

.feedback.success {
  background: #f0fdf4;
  color: #166534
}

.feedback.info {
  background: #eff6ff;
  color: #1d4ed8
}

.feedback.warn {
  background: #fffbeb;
  color: #b45309
}

.status-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px
}

.status-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 800
}

.status-chip.success,
.fact.success {
  background: #dcfce7;
  border-color: #bbf7d0;
  color: #166534
}

.status-chip.warn,
.fact.warn {
  background: #ffedd5;
  border-color: #fdba74;
  color: #c2410c
}

.status-chip.info,
.fact.info {
  background: #dbeafe;
  border-color: #bfdbfe;
  color: #1d4ed8
}

.status-chip.neutral,
.fact.neutral {
  background: #f1f5f9;
  color: #475569
}

.type-badge {
  border-radius: 999px;
  padding: 6px 10px;
  background: #e2e8f0;
  color: #334155;
  font-size: 12px;
  font-weight: 800;
  text-transform: capitalize
}

.preview-block {
  margin-top: 18px
}

.preview-block pre {
  margin: 12px 0 0;
  max-height: 420px;
  overflow: auto;
  border-radius: 16px;
  background: #0f172a;
  color: #e2e8f0;
  padding: 18px;
  white-space: pre-wrap;
  word-break: break-word
}

.article-block {
  padding: 18px
}

.guide-preview {
  margin-top: 12px
}

.guide-preview :deep(pre) {
  margin: 1rem 0;
  padding: 1rem 1.1rem;
  border-radius: 16px;
  background: #0f172a;
  overflow-x: auto
}

.guide-preview :deep(pre code) {
  color: #e2e8f0
}

.guide-preview :deep(code:not(pre code)) {
  background: #e2e8f0;
  border-radius: 6px;
  padding: .08rem .32rem
}

.guide-preview :deep(img) {
  max-width: 100%;
  border-radius: 14px
}

.empty {
  min-height: 320px;
  display: grid;
  place-items: center;
  text-align: center;
  color: #64748b;
  border: 1px dashed #cbd5e1;
  border-radius: 20px;
  background: #f8fafc;
  margin-top: 18px
}

@keyframes blink {

  0%,
  46% {
    opacity: 1
  }

  47%,
  100% {
    opacity: 0
  }
}

@media (max-width:1280px) {

  .hero,
  .workspace {
    grid-template-columns: 1fr
  }
}

@media (max-width:860px) {
  .page {
    padding: 16px
  }

  .topbar,
  .row,
  .between,
  .toolbar,
  .section-head {
    flex-direction: column;
    align-items: flex-start
  }

  .metric-grid,
  .form-grid {
    grid-template-columns: 1fr
  }

  .topbar,
  .hero,
  .card {
    padding: 18px
  }
}
</style>
