<script setup>
import SubjectiveGradingRubricPanel from './SubjectiveGradingRubricPanel.vue'
// 录题编辑面板只负责承载表单输入与按钮操作，
// 真正的校验、预览和发布逻辑都由上层工作区 composable 提供。
const props = defineProps({
  form: {
    type: Object,
    required: true
  },
  options: {
    type: Array,
    required: true
  },
  pointSuggestions: {
    type: Array,
    required: true
  },
  pointIds: {
    type: Array,
    required: true
  },
  isChoice: {
    type: Boolean,
    default: true
  },
  availableAnswerKeys: {
    type: Array,
    required: true
  },
  maxChoiceOptions: {
    type: Number,
    default: 6
  },
  uploadingImage: {
    type: Boolean,
    default: false
  },
  loadingAction: {
    type: String,
    default: ''
  },
  generatingRubric: {
    type: Boolean,
    default: false
  },
  errorText: {
    type: String,
    default: ''
  },
  successText: {
    type: String,
    default: ''
  },
  gradingRubricWarnings: {
    type: Array,
    default: () => []
  },
  gradingRubricDebug: {
    type: Object,
    default: null
  },
  gradingRubricReviewWarnings: {
    type: Array,
    default: () => []
  },
  togglePoint: {
    type: Function,
    required: true
  },
  ensureAnswerStillValid: {
    type: Function,
    required: true
  },
  addOption: {
    type: Function,
    required: true
  },
  removeOption: {
    type: Function,
    required: true
  },
  openStemImagePicker: {
    type: Function,
    required: true
  },
  handleStemImageSelected: {
    type: Function,
    required: true
  },
  rememberStemSelection: {
    type: Function,
    required: true
  },
  rememberAnalysisSelection: {
    type: Function,
    required: true
  },
  handleStemPaste: {
    type: Function,
    required: true
  },
  handleAnalysisPaste: {
    type: Function,
    required: true
  },
  handleOptionPaste: {
    type: Function,
    required: true
  },
  setStemImageInputRef: {
    type: Function,
    required: true
  },
  setStemTextareaRef: {
    type: Function,
    required: true
  },
  setAnalysisTextareaRef: {
    type: Function,
    required: true
  },
  generateGradingRubric: {
    type: Function,
    required: true
  },
  publishGradingRubricDraft: {
    type: Function,
    required: true
  },
  runAction: {
    type: Function,
    required: true
  }
})

const subQuestionText = defineModel('subQuestionText', {
  type: String,
  default: ''
})
const gradingRubric = defineModel('gradingRubric', {
  type: Object,
  default: () => ({})
})
const gradingRubricDraft = defineModel('gradingRubricDraft', {
  type: Object,
  default: () => ({})
})
</script>

<template>
  <section class="panel card">
    <div class="row between">
      <div>
        <p class="kicker">Editor</p>
        <h2>编辑内容</h2>
        <p class="muted small">左侧填写内容，右侧查看预览与输出结果。</p>
      </div>
    </div>

    <section class="section">
      <div class="section-head">
        <h3>基本信息</h3>
        <span>年份 / 题号 / 题型 / 学科</span>
      </div>
      <div class="form-grid">
        <label><span>年份</span><input v-model.number="props.form.year" type="number" min="2000" max="2100" /></label>
        <label><span>题号</span><input v-model.number="props.form.questionId" type="number" min="1" /></label>
        <label>
          <span>题型</span>
          <select v-model="props.form.type">
            <option value="choice">选择题</option>
            <option value="subjective">主观题</option>
          </select>
        </label>
        <label>
          <span>学科</span>
          <select v-model="props.form.subject">
            <option value="ds">数据结构</option>
            <option value="co">组成原理</option>
            <option value="os">操作系统</option>
            <option value="cn">计算机网络</option>
          </select>
        </label>
        <label class="full"><span>标题</span><input v-model="props.form.title" type="text" placeholder="例如：时间复杂度 / 银行家算法 / AOE 网" /></label>
        <label class="full">
          <span>知识点编号</span>
          <textarea v-model="props.form.pointIdsText" rows="2" placeholder="例如：DS-1-1, DS-5-5"></textarea>
        </label>
      </div>
    </section>

    <section class="section">
      <div class="section-head">
        <h3>快捷选择知识点</h3>
        <span>点击即可添加或取消</span>
      </div>
      <div class="point-grid">
        <button
          v-for="point in props.pointSuggestions"
          :key="point.id"
          type="button"
          class="point-chip"
          :class="{ active: props.pointIds.includes(point.id) }"
          @click="props.togglePoint(point.id)"
        >
          <span>{{ point.id }}</span><small>{{ point.name }}</small>
        </button>
      </div>
    </section>

    <section class="section">
      <div class="section-head">
        <h3>{{ props.isChoice ? '选项与答案' : '主观题结构' }}</h3>
        <span>{{ props.isChoice ? '可自由增减选项' : '默认由 AI 根据完整题干自动识别小问' }}</span>
      </div>
      <template v-if="props.isChoice">
        <div class="row between">
          <label class="answer-select">
            <span>正确答案</span>
            <select v-model="props.form.answer">
              <option v-for="key in props.availableAnswerKeys.length ? props.availableAnswerKeys : ['A']" :key="key" :value="key">{{ key }}</option>
            </select>
          </label>
          <button type="button" class="ghost-btn" :disabled="props.options.length >= props.maxChoiceOptions" @click="props.addOption">添加选项</button>
        </div>
        <p class="muted small field-helper">选项支持直接粘贴图片，系统会自动上传并插入。</p>
        <div class="option-grid">
          <article v-for="(option, index) in props.options" :key="option.key" class="option-card">
            <div class="row between">
              <strong>选项 {{ option.key }}</strong>
              <button type="button" class="link-btn" :disabled="props.options.length <= 2" @click="props.removeOption(index)">删除</button>
            </div>
            <textarea
              v-model="option.text"
              rows="4"
              :placeholder="`请输入选项 ${option.key}`"
              @input="props.ensureAnswerStillValid"
              @paste="props.handleOptionPaste(option, $event)"
            ></textarea>
          </article>
        </div>
      </template>
      <details v-else class="manual-subquestions">
        <summary>高级编辑：手动微调题目小问</summary>
        <label class="full">
          <span>主观题小问（可选，每行一条）</span>
          <textarea
            v-model="subQuestionText"
            rows="5"
            placeholder="通常无需预先填写。AI 生成评分依据时会根据完整题干自动拆出全部小问；这里只用于生成后人工微调。"
          ></textarea>
        </label>
      </details>
      <SubjectiveGradingRubricPanel
        v-if="!props.isChoice"
        v-model:grading-rubric="gradingRubric"
        v-model:grading-rubric-draft="gradingRubricDraft"
        :generating="props.generatingRubric"
        :debug-data="props.gradingRubricDebug"
        :warnings="props.gradingRubricWarnings"
        :review-warnings="props.gradingRubricReviewWarnings"
        :generate-rubric="props.generateGradingRubric"
        :publish-draft="props.publishGradingRubricDraft"
      />
    </section>

    <section class="section">
      <div class="section-head">
        <h3>题干与解析</h3>
        <div class="row wrap section-actions">
          <span>支持格式化文本、公式、代码块和图片</span>
          <button
            type="button"
            class="ghost-btn"
            :disabled="props.uploadingImage || Number(props.form.year) <= 0 || Number(props.form.questionId) <= 0"
            @click="props.openStemImagePicker"
          >
            {{ props.uploadingImage ? '上传中...' : '上传图片' }}
          </button>
        </div>
      </div>
      <input
        :ref="props.setStemImageInputRef"
        class="sr-only"
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif"
        @change="props.handleStemImageSelected"
      />
      <p class="muted small field-helper">
        可直接粘贴图片，也可手动上传并插入到当前输入位置。素材会保存到对应题目的资源目录：
        <code>assets/question-assets/{{ props.form.year }}/{{ props.form.questionId }}/</code>。
      </p>
      <label class="full">
        <span>题干</span>
        <textarea
          :ref="props.setStemTextareaRef"
          v-model="props.form.stem"
          rows="10"
          placeholder="请输入题干"
          @focus="props.rememberStemSelection"
          @click="props.rememberStemSelection"
          @keyup="props.rememberStemSelection"
          @paste="props.handleStemPaste"
          @select="props.rememberStemSelection"
        ></textarea>
      </label>
      <label class="full">
        <span>解析</span>
        <textarea
          :ref="props.setAnalysisTextareaRef"
          v-model="props.form.analysis"
          rows="8"
          placeholder="请输入解析内容"
          @focus="props.rememberAnalysisSelection"
          @click="props.rememberAnalysisSelection"
          @keyup="props.rememberAnalysisSelection"
          @paste="props.handleAnalysisPaste"
          @select="props.rememberAnalysisSelection"
        ></textarea>
      </label>
    </section>

    <div class="toolbar">
      <label class="row"><input v-model="props.form.overwrite" type="checkbox" /><span>覆盖同名源文件</span></label>
      <div class="row wrap">
        <button type="button" class="ghost-btn" :disabled="props.loadingAction !== ''" @click="props.runAction('preview')">
          {{ props.loadingAction === 'preview' ? '生成中...' : '生成预览' }}
        </button>
        <button type="button" class="ghost-btn strong" :disabled="props.loadingAction !== ''" @click="props.runAction('save')">
          {{ props.loadingAction === 'save' ? '保存中...' : '保存源文件' }}
        </button>
        <button type="button" class="primary-btn" :disabled="props.loadingAction !== ''" @click="props.runAction('publish')">
          {{ props.loadingAction === 'publish' ? '发布中...' : '发布到题库' }}
        </button>
      </div>
    </div>

    <p v-if="props.errorText" class="feedback error">{{ props.errorText }}</p>
    <p v-if="props.successText" class="feedback success">{{ props.successText }}</p>
  </section>
</template>

<style scoped>
.panel,.card{padding:22px}.row,.between{display:flex;gap:12px}.between{justify-content:space-between;align-items:flex-start}.row{align-items:center}.wrap{flex-wrap:wrap}
.kicker{margin:0 0 6px;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:#2563eb}
.muted,.small,.section-head span{color:#64748b}.small{font-size:13px}
.form-grid,.option-grid,.point-grid{display:grid;gap:18px}.form-grid{grid-template-columns:repeat(4,minmax(0,1fr));margin-top:12px}.option-grid{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:12px}.point-grid{grid-template-columns:repeat(auto-fit,minmax(180px,1fr));margin-top:12px}.full{grid-column:1/-1}
label,.answer-select{display:grid;gap:8px}input,select,textarea{width:100%;border:1px solid #dbe3ee;border-radius:16px;background:#fff;color:#0f172a;font:inherit;padding:12px 14px;transition:border-color .2s ease,box-shadow .2s ease}textarea{resize:vertical;min-height:96px}input:focus,select:focus,textarea:focus{outline:none;border-color:#60a5fa;box-shadow:0 0 0 4px rgba(96,165,250,.15)}
.ghost-btn,.primary-btn,.link-btn,.point-chip{cursor:pointer;transition:all .18s ease}.ghost-btn,.primary-btn{border-radius:999px;padding:10px 16px;font-size:13px;font-weight:800}.ghost-btn{border:1px solid #dbe3ee;background:#fff;color:#334155}.ghost-btn.strong{border-color:#93c5fd;background:#eff6ff;color:#1d4ed8}.primary-btn{border:1px solid #2563eb;background:linear-gradient(180deg,#2563eb 0%,#1d4ed8 100%);color:#fff;box-shadow:0 12px 24px rgba(37,99,235,.22)}.ghost-btn:hover,.primary-btn:hover,.point-chip:hover{transform:translateY(-1px)}.ghost-btn:disabled,.primary-btn:disabled,.link-btn:disabled{opacity:.6;cursor:not-allowed;transform:none;box-shadow:none}
.point-chip{text-align:left;border:1px solid #dbe3ee;border-radius:16px;background:#fff;padding:10px 12px}.point-chip span{display:block;color:#2563eb;font-size:12px;font-weight:800}.point-chip small{line-height:1.7}.point-chip.active{border-color:#60a5fa;background:#eff6ff;box-shadow:0 10px 18px rgba(59,130,246,.12)}
.section+.section{margin-top:16px}.section-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;margin-bottom:12px}.section-actions{justify-content:flex-end}.field-helper{margin:0 0 12px}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.option-card{border:1px solid #e5edf7;border-radius:18px;background:#fcfdff;padding:16px}.toolbar{display:flex;justify-content:space-between;gap:16px;align-items:center;margin-top:18px}.feedback{margin:14px 0 0;border-radius:14px;padding:12px 14px;font-size:13px}.feedback.error{background:#fef2f2;color:#b91c1c}.feedback.success{background:#f0fdf4;color:#166534}.link-btn{border:none;background:transparent;color:#2563eb;font-size:12px;font-weight:700}
.manual-subquestions{display:grid;gap:10px;border:1px dashed #dbe3ee;border-radius:18px;background:#fcfdff;padding:14px;margin-bottom:14px}.manual-subquestions summary{cursor:pointer;font-weight:800;color:#334155}
@media (max-width:860px){.row,.between,.toolbar,.section-head{flex-direction:column;align-items:flex-start}.form-grid,.option-grid{grid-template-columns:1fr}}
</style>
