<script setup>
import { computed } from 'vue'
import { getVisibleSubQuestions } from '../../utils/subQuestionDisplay'

const props = defineProps({
  question: {
    type: Object,
    required: true
  },
  answer: {
    type: Object,
    required: true
  },
  imageState: {
    type: Object,
    default: () => ({})
  },
  renderMarkdown: {
    type: Function,
    default: (value) => String(value || '')
  }
})

const emit = defineEmits([
  'update-subjective-answer-mode',
  'update-subjective-answer',
  'upload-subjective-answer-image'
])

const visibleSubQuestions = computed(() =>
  getVisibleSubQuestions(props.question?.subQuestions || [], props.question?.stem || '')
)

function handleFileChange(event, questionUid) {
  const file = event?.target?.files?.[0] || null
  if (!file) return
  emit('upload-subjective-answer-image', questionUid, file)
  event.target.value = ''
}

function setAnswerMode(questionUid, mode) {
  emit('update-subjective-answer-mode', questionUid, mode)
}
</script>

<template>
  <section class="exam-subjective-panel">
    <div v-if="visibleSubQuestions.length" class="exam-subjective-prompts">
      <p class="exam-subjective-prompts-title">作答要求</p>
      <ol class="exam-subjective-prompts-list">
        <li
          v-for="(item, index) in visibleSubQuestions"
          :key="item.id"
          class="exam-subjective-prompts-item"
        >
          <span v-if="visibleSubQuestions.length > 1" class="exam-subjective-prompts-index">({{ index + 1 }})</span>
          <div class="exam-subjective-prompts-text markdown-content" v-html="renderMarkdown(item.stem)"></div>
        </li>
      </ol>
    </div>

    <div class="ocr-module-container">
      <div class="ocr-header">
        <div class="ocr-heading">
          <span class="ocr-step-chip">作答方式</span>
          <h3 class="ocr-title">主观题作答</h3>
        </div>
        <p class="ocr-tooltip">图片作答会保留原图，交卷后自动识别。</p>
      </div>

      <div class="answer-mode-toggle" role="group" aria-label="主观题作答方式">
        <button
          type="button"
          class="mode-toggle-btn"
          :class="{ active: answer.subjectiveAnswerMode !== 'image' }"
          @click="setAnswerMode(question.questionUid, 'text')"
        >
          文本作答
        </button>
        <button
          type="button"
          class="mode-toggle-btn"
          :class="{ active: answer.subjectiveAnswerMode === 'image' }"
          @click="setAnswerMode(question.questionUid, 'image')"
        >
          图片作答
        </button>
      </div>

      <label
        v-if="answer.subjectiveAnswerMode === 'image' && !answer.subjectiveAnswerAttachment?.url"
        class="ocr-upload-dropzone"
        :class="{ 'is-busy': imageState.uploading }"
      >
        <input
          class="ocr-file-input"
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif"
          :disabled="imageState.uploading"
          @change="handleFileChange($event, question.questionUid)"
        >
        <span class="upload-icon" aria-hidden="true"></span>
        <span class="upload-text">{{ imageState.uploading ? '正在上传...' : '上传图片' }}</span>
        <span class="upload-subtext">
          {{ imageState.uploading ? '请稍候。' : '支持 JPG / PNG / WEBP / GIF，最大 5MB。' }}
        </span>
      </label>

      <div v-else-if="answer.subjectiveAnswerMode === 'image'" class="ocr-preview-area">
        <div class="preview-image-box">
          <div class="preview-image-frame">
            <img :src="answer.subjectiveAnswerAttachment.url" alt="已上传图片" class="preview-img">
          </div>
          <div class="image-actions">
            <span class="preview-label">已上传图片</span>
            <a :href="answer.subjectiveAnswerAttachment.url" target="_blank" rel="noreferrer" class="link-btn">查看图片</a>
          </div>
        </div>

        <div class="preview-controls">
          <p class="status-label">已保存</p>
          <p class="status-text">交卷后自动识别并判分。</p>
          <div class="btn-group">
            <label class="btn-secondary ocr-inline-upload" :class="{ 'is-disabled': imageState.uploading }">
              <input
                class="ocr-file-input"
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif"
                :disabled="imageState.uploading"
                @change="handleFileChange($event, question.questionUid)"
              >
              <span>{{ imageState.uploading ? '上传中...' : '重新上传' }}</span>
            </label>
          </div>
        </div>
      </div>

      <p v-if="imageState.errorText" class="ocr-error-text">{{ imageState.errorText }}</p>
    </div>

    <textarea
      v-if="answer.subjectiveAnswerMode !== 'image'"
      class="exam-subjective-input"
      :value="answer.subjectiveAnswer"
      maxlength="5000"
      placeholder="填写推导过程和关键结论。"
      @input="emit('update-subjective-answer', question.questionUid, $event.target.value)"
    ></textarea>
  </section>
</template>

<style scoped>
.exam-subjective-panel {
  --ocr-primary: #4f80ff;
  --ocr-primary-strong: #4f80ff;
  --ocr-primary-soft: rgba(79, 128, 255, 0.14);
  --ocr-border: #eaecef;
  --ocr-surface: #fafafa;
  --ocr-surface-strong: #ffffff;
  --ocr-text: #1f2937;
  --ocr-text-muted: #667085;
  --ocr-danger: #b91c1c;
  --ocr-shadow: none;
  --ocr-shadow-soft: none;
  display: grid;
  gap: 16px;
}

.exam-subjective-prompts {
  display: grid;
  gap: 8px;
  padding: 20px;
  border: 1px solid #f0f0f0;
  border-radius: 8px;
  background: #ffffff;
}

.exam-subjective-prompts-title {
  margin: 0;
  color: var(--ocr-text);
  font-size: 15px;
  font-weight: 800;
}

.exam-subjective-prompts-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 8px;
}

.exam-subjective-prompts-item {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  color: var(--ocr-text);
  line-height: 1.75;
}

.exam-subjective-prompts-index {
  flex-shrink: 0;
  color: var(--ocr-text-muted);
  font-size: 14px;
  line-height: 1.75;
}

.exam-subjective-prompts-text :deep(p) {
  margin: 0;
}

.ocr-module-container {
  position: relative;
  overflow: hidden;
  border: 1px solid #f0f0f0;
  border-radius: 8px;
  background: #fafafa;
  box-shadow: var(--ocr-shadow);
  padding: 20px;
  display: grid;
  gap: 16px;
}

.ocr-header {
  display: grid;
  gap: 0.45rem;
}

.answer-mode-toggle {
  display: inline-flex;
  width: fit-content;
  gap: 4px;
  padding: 4px;
  border: 1px solid #dbe5ff;
  border-radius: 8px;
  background: #f0f4ff;
}

.mode-toggle-btn {
  border: 1px solid transparent;
  border-radius: 4px;
  background: transparent;
  color: #667085;
  cursor: pointer;
  font-size: 14px;
  font-weight: 800;
  padding: 8px 14px;
}

.mode-toggle-btn.active {
  border-color: #4f80ff;
  background: #ffffff;
  color: #4f80ff;
  box-shadow: none;
}

.ocr-heading {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.ocr-step-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  padding: 0 8px;
  border-radius: 4px;
  border: 1px solid #eaecef;
  background: #ffffff;
  color: var(--ocr-primary-strong);
  font-size: 12px;
  font-weight: 800;
}

.ocr-title {
  margin: 0;
  color: var(--ocr-text);
  font-size: 16px;
  font-weight: 800;
}

.ocr-tooltip {
  margin: 0;
  max-width: 42rem;
  color: var(--ocr-text-muted);
  font-size: 14px;
  line-height: 1.75;
}

.ocr-upload-dropzone,
.ocr-preview-copy,
.ocr-preview-actions {
  position: relative;
}

/* Hidden native input preserves current upload flow while making the full area clickable. */
.ocr-file-input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

/* Default upload state: calm dashed surface with crisp hover/focus feedback. */
.ocr-upload-dropzone {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 24px 16px;
  border: 1px dashed #bfcff7;
  border-radius: 8px;
  background: #ffffff;
  text-align: center;
  cursor: pointer;
  transition: border-color 180ms ease, background-color 180ms ease;
}

.ocr-upload-dropzone:hover,
.ocr-upload-dropzone:focus-within {
  border-color: #4f80ff;
  background: #f5f8ff;
}

.ocr-upload-dropzone.is-busy {
  cursor: progress;
  border-style: solid;
  border-color: rgba(79, 128, 255, 0.3);
}

.upload-icon {
  position: relative;
  inline-size: 48px;
  block-size: 48px;
  border-radius: 8px;
  background: #f0f4ff;
}

.upload-icon::before,
.upload-icon::after {
  content: '';
  position: absolute;
  left: 50%;
  transform: translateX(-50%);
}

.upload-icon::before {
  top: 0.72rem;
  inline-size: 0.9rem;
  block-size: 1.05rem;
  border-radius: 999px 999px 0 0;
  border-left: 2px solid var(--ocr-primary);
  border-top: 2px solid var(--ocr-primary);
  border-right: 2px solid var(--ocr-primary);
}

.upload-icon::after {
  bottom: 0.8rem;
  inline-size: 1.45rem;
  block-size: 0.58rem;
  border: 2px solid var(--ocr-primary);
  border-top: 0;
  border-radius: 0 0 999px 999px;
}

.upload-text {
  color: var(--ocr-text);
  font-size: 15px;
  font-weight: 800;
}

.upload-subtext {
  color: var(--ocr-text-muted);
  font-size: 13px;
  line-height: 1.6;
}

.ocr-preview-area {
  display: grid;
  grid-template-columns: minmax(0, auto) minmax(15rem, 1fr);
  gap: 16px;
  align-items: center;
  padding: 16px;
  border: 1px solid #eaecef;
  border-radius: 8px;
  background: #ffffff;
  box-shadow: var(--ocr-shadow-soft);
}

.preview-image-box {
  display: grid;
  gap: 0.6rem;
}

.preview-image-frame {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-inline-size: 10rem;
  max-inline-size: min(100%, 16rem);
  min-block-size: 7.5rem;
  padding: 8px;
  border-radius: 8px;
  border: 1px solid var(--ocr-border);
  background: #fafafa;
}

.preview-img {
  display: block;
  max-inline-size: 100%;
  block-size: 7.5rem;
  object-fit: contain;
  border-radius: 6px;
  border: 1px solid rgba(226, 232, 240, 0.94);
  background: #ffffff;
}

.image-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  flex-wrap: wrap;
}

.preview-label,
.ocr-preview-label {
  color: var(--ocr-text);
  font-size: 13px;
  font-weight: 700;
}

.link-btn,
.ocr-preview-copy a {
  color: var(--ocr-primary-strong);
  font-size: 13px;
  font-weight: 700;
  text-decoration: none;
  transition: color 160ms ease, opacity 160ms ease;
}

.link-btn:hover,
.ocr-preview-copy a:hover {
  color: #2f63e0;
}

.ocr-preview-copy,
.ocr-preview-actions {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
}

.preview-controls {
  display: grid;
  gap: 0.72rem;
  align-content: center;
}

.status-label {
  margin: 0;
  color: var(--ocr-text);
  font-size: 14px;
  font-weight: 800;
}

.status-text {
  margin: 0;
  color: var(--ocr-text-muted);
  font-size: 14px;
  line-height: 1.75;
}

.btn-group {
  display: flex;
  flex-wrap: wrap;
  gap: 0.68rem;
}

.btn-primary,
.btn-secondary,
.primary-ocr-btn,
.secondary-ocr-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 32px;
  border-radius: 4px;
  font-size: 14px;
  font-weight: 800;
  padding: 0 16px;
  cursor: pointer;
  transition: border-color 180ms ease, background-color 180ms ease, color 180ms ease, opacity 180ms ease;
}

.btn-primary,
.primary-ocr-btn {
  border: 1px solid #4f80ff;
  background: #4f80ff;
  color: #ffffff;
  box-shadow: none;
}

.btn-secondary,
.secondary-ocr-btn {
  border: 1px solid #d0d5dd;
  background: #ffffff;
  color: var(--ocr-text);
  box-shadow: none;
}

.btn-primary:hover:not(:disabled),
.btn-secondary:hover:not(:disabled),
.primary-ocr-btn:hover:not(:disabled),
.secondary-ocr-btn:hover:not(:disabled),
.ocr-inline-upload:hover:not(.is-disabled) {
  border-color: #4f80ff;
}

.ocr-inline-upload {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.ocr-inline-upload.is-disabled {
  opacity: 0.62;
  cursor: progress;
}

.ocr-error-text {
  margin: 0;
  padding: 12px 14px;
  border-radius: 8px;
  border: 1px solid rgba(254, 202, 202, 0.92);
  background: rgba(254, 242, 242, 0.9);
  color: var(--ocr-danger);
  font-size: 13px;
}

/* OCR result remains the second step in the workflow, visually calmer than the upload surface. */
.ocr-preview-box {
  display: grid;
  gap: 0.68rem;
  padding: 0.9rem;
  border: 1px solid rgba(226, 232, 240, 0.96);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.86);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 12px 26px rgba(148, 163, 184, 0.08);
}

.ocr-warning-count {
  color: #92400e;
  font-size: 0.8rem;
  font-weight: 700;
}

.ocr-preview-text {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  border-radius: 18px;
  border: 1px solid rgba(226, 232, 240, 0.94);
  background: rgba(255, 255, 255, 0.96);
  padding: 0.82rem 0.88rem;
  color: #334155;
  font-size: 0.86rem;
  line-height: 1.8;
}

.ocr-warning-list {
  margin: 0;
  padding-left: 1.1rem;
  color: #7c2d12;
  font-size: 0.82rem;
}

.btn-primary:disabled,
.btn-secondary:disabled,
.primary-ocr-btn:disabled,
.secondary-ocr-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  box-shadow: none;
  transform: none;
}

.exam-subjective-input {
  width: 100%;
  min-height: 280px;
  resize: vertical;
  border-radius: 8px;
  border: 1px solid #eaecef;
  background: #ffffff;
  box-shadow: none;
  padding: 16px;
  color: #333333;
  font-size: 15px;
  line-height: 1.8;
}

.exam-subjective-input:focus {
  outline: 2px solid rgba(79, 128, 255, 0.18);
  border-color: #4f80ff;
}

@media (max-width: 640px) {
  .ocr-heading,
  .ocr-preview-copy,
  .ocr-preview-actions {
    flex-direction: column;
    align-items: flex-start;
  }

  .ocr-preview-area {
    grid-template-columns: 1fr;
    padding: 0.82rem;
  }

  .preview-image-frame {
    inline-size: 100%;
    max-inline-size: none;
  }

  .preview-img {
    inline-size: 100%;
    max-inline-size: none;
    block-size: 7rem;
  }

  .btn-group,
  .ocr-preview-actions {
    inline-size: 100%;
    flex-direction: column;
  }

  .btn-primary,
  .btn-secondary,
  .ocr-inline-upload,
  .primary-ocr-btn,
  .secondary-ocr-btn {
    inline-size: 100%;
  }

  .ocr-module-container {
    padding: 16px;
  }
}
</style>
