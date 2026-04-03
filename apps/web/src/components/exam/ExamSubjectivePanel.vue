<script setup>
defineProps({
  question: {
    type: Object,
    required: true
  },
  answer: {
    type: Object,
    required: true
  },
  ocrState: {
    type: Object,
    default: () => ({})
  }
})

const emit = defineEmits([
  'update-subjective-answer',
  'run-subjective-ocr',
  'confirm-subjective-ocr',
  'dismiss-subjective-ocr'
])

function handleFileChange(event, questionUid) {
  const file = event?.target?.files?.[0] || null
  if (!file) return
  emit('run-subjective-ocr', questionUid, file)
  event.target.value = ''
}
</script>

<template>
  <section class="exam-subjective-panel">
    <div class="ocr-module-container">
      <div class="ocr-header">
        <div class="ocr-heading">
          <span class="ocr-step-chip">处理前</span>
          <h3 class="ocr-title">手写作答 OCR</h3>
        </div>
        <p class="ocr-tooltip">上传手写作答图后先识别预览，确认无误后再替换当前文本作答。</p>
      </div>

      <label
        v-if="!answer.subjectiveAnswerAttachment?.url"
        class="ocr-upload-dropzone"
        :class="{ 'is-busy': ocrState.uploading }"
      >
        <input
          class="ocr-file-input"
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif"
          :disabled="ocrState.uploading"
          @change="handleFileChange($event, question.questionUid)"
        >
        <span class="upload-icon" aria-hidden="true"></span>
        <span class="upload-text">{{ ocrState.uploading ? '正在上传并识别图片...' : '点击或将图片拖拽到此处上传' }}</span>
        <span class="upload-subtext">
          {{ ocrState.uploading ? '请稍候，识别完成后会自动生成文本预览。' : '支持 JPG / PNG / WEBP / GIF，最大 5MB' }}
        </span>
      </label>

      <div v-else class="ocr-preview-area">
        <div class="preview-image-box">
          <div class="preview-image-frame">
            <img :src="answer.subjectiveAnswerAttachment.url" alt="当前留档图片" class="preview-img">
          </div>
          <div class="image-actions">
            <span class="preview-label">当前留档图片</span>
            <a :href="answer.subjectiveAnswerAttachment.url" target="_blank" rel="noreferrer" class="link-btn">查看原图</a>
          </div>
        </div>

        <div class="preview-controls">
          <p class="status-label">{{ ocrState.previewText ? '图片已就绪' : '留档已保存' }}</p>
          <p class="status-text">
            {{
              ocrState.previewText
                ? 'OCR 已完成识别，确认后会用识别结果替换下方文本作答。'
                : '当前图片已保存留档。你可以查看原图，或重新上传以刷新识别结果。'
            }}
          </p>
          <div class="btn-group">
            <label class="btn-secondary ocr-inline-upload" :class="{ 'is-disabled': ocrState.uploading }">
              <input
                class="ocr-file-input"
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif"
                :disabled="ocrState.uploading"
                @change="handleFileChange($event, question.questionUid)"
              >
              <span>{{ ocrState.uploading ? '识别中...' : '重新上传' }}</span>
            </label>
            <button
              type="button"
              class="btn-primary"
              :disabled="!ocrState.previewText || ocrState.uploading"
              @click="emit('confirm-subjective-ocr', question.questionUid, ocrState.previewText)"
            >
              {{ ocrState.previewText ? '使用识别结果替换文本' : '等待识别结果' }}
            </button>
          </div>
        </div>
      </div>

      <p v-if="ocrState.errorText" class="ocr-error-text">{{ ocrState.errorText }}</p>

      <div v-if="ocrState.previewText || (ocrState.warnings && ocrState.warnings.length)" class="ocr-preview-box">
        <div class="ocr-preview-copy">
          <span class="ocr-preview-label">OCR 识别预览</span>
          <span v-if="ocrState.warnings?.length" class="ocr-warning-count">{{ `注意 ${ocrState.warnings.length} 处` }}</span>
        </div>
        <pre v-if="ocrState.previewText" class="ocr-preview-text">{{ ocrState.previewText }}</pre>
        <ul v-if="ocrState.warnings?.length" class="ocr-warning-list">
          <li v-for="warning in ocrState.warnings" :key="warning">{{ warning }}</li>
        </ul>
        <div class="ocr-preview-actions">
          <button
            type="button"
            class="primary-ocr-btn"
            :disabled="!ocrState.previewText"
            @click="emit('confirm-subjective-ocr', question.questionUid, ocrState.previewText)"
          >
            确认替换作答
          </button>
          <button type="button" class="secondary-ocr-btn" @click="emit('dismiss-subjective-ocr', question.questionUid)">
            关闭预览
          </button>
        </div>
      </div>
    </div>

    <textarea
      class="exam-subjective-input"
      :value="answer.subjectiveAnswer"
      maxlength="5000"
      placeholder="按正式考试的节奏写下推导过程和关键结论。"
      @input="emit('update-subjective-answer', question.questionUid, $event.target.value)"
    ></textarea>
  </section>
</template>

<style scoped>
.exam-subjective-panel {
  --ocr-primary: #3b82f6;
  --ocr-primary-strong: #2563eb;
  --ocr-primary-soft: rgba(59, 130, 246, 0.14);
  --ocr-border: #e2e8f0;
  --ocr-surface: #f8fafc;
  --ocr-surface-strong: #ffffff;
  --ocr-text: #1e293b;
  --ocr-text-muted: #64748b;
  --ocr-danger: #b91c1c;
  --ocr-shadow: 0 18px 38px rgba(15, 23, 42, 0.08);
  --ocr-shadow-soft: 0 10px 24px rgba(148, 163, 184, 0.12);
  display: grid;
  gap: 1rem;
}

/* OCR workflow card: keeps the upload/recognition step visually grouped. */
.ocr-module-container {
  position: relative;
  overflow: hidden;
  border: 1px solid rgba(191, 219, 254, 0.84);
  border-radius: 26px;
  background:
    radial-gradient(circle at top right, rgba(96, 165, 250, 0.16), transparent 28%),
    linear-gradient(180deg, rgba(248, 250, 252, 0.96) 0%, rgba(255, 255, 255, 0.98) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    var(--ocr-shadow);
  padding: 1rem;
  display: grid;
  gap: 0.9rem;
}

.ocr-header {
  display: grid;
  gap: 0.45rem;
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
  min-height: 1.75rem;
  padding: 0.2rem 0.72rem;
  border-radius: 999px;
  background: rgba(219, 234, 254, 0.92);
  color: var(--ocr-primary-strong);
  font-size: 0.76rem;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.ocr-title {
  margin: 0;
  color: var(--ocr-text);
  font-size: 1rem;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.ocr-tooltip {
  margin: 0;
  max-width: 42rem;
  color: var(--ocr-text-muted);
  font-size: 0.84rem;
  line-height: 1.7;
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
  gap: 0.48rem;
  padding: 1.35rem 1rem;
  border: 1.5px dashed rgba(148, 163, 184, 0.45);
  border-radius: 24px;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(248, 250, 252, 0.96) 100%);
  text-align: center;
  cursor: pointer;
  transition:
    border-color 180ms ease,
    background-color 180ms ease,
    transform 180ms ease,
    box-shadow 180ms ease;
}

.ocr-upload-dropzone:hover,
.ocr-upload-dropzone:focus-within {
  border-color: rgba(59, 130, 246, 0.82);
  background:
    linear-gradient(180deg, rgba(239, 246, 255, 0.96) 0%, rgba(248, 250, 252, 0.98) 100%);
  box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.08);
  transform: translateY(-1px);
}

.ocr-upload-dropzone.is-busy {
  cursor: progress;
  border-style: solid;
  border-color: rgba(59, 130, 246, 0.3);
  box-shadow: none;
  transform: none;
}

.upload-icon {
  position: relative;
  inline-size: 3.15rem;
  block-size: 3.15rem;
  border-radius: 18px;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.28), transparent 56%),
    linear-gradient(180deg, rgba(219, 234, 254, 0.9) 0%, rgba(239, 246, 255, 0.86) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.72),
    0 10px 22px rgba(59, 130, 246, 0.1);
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
  font-size: 0.95rem;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.upload-subtext {
  color: var(--ocr-text-muted);
  font-size: 0.82rem;
  line-height: 1.6;
}

/* Uploaded state: thumbnail and actions become the primary working surface. */
.ocr-preview-area {
  display: grid;
  grid-template-columns: minmax(0, auto) minmax(15rem, 1fr);
  gap: 1rem;
  align-items: center;
  padding: 0.9rem;
  border: 1px solid rgba(226, 232, 240, 0.96);
  border-radius: 24px;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.94) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    var(--ocr-shadow-soft);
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
  padding: 0.42rem;
  border-radius: 20px;
  border: 1px solid var(--ocr-border);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 100%);
}

.preview-img {
  display: block;
  max-inline-size: 100%;
  block-size: 7.5rem;
  object-fit: contain;
  border-radius: 14px;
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
  font-size: 0.82rem;
  font-weight: 700;
}

.link-btn,
.ocr-preview-copy a {
  color: var(--ocr-primary-strong);
  font-size: 0.82rem;
  font-weight: 700;
  text-decoration: none;
  transition: color 160ms ease, opacity 160ms ease;
}

.link-btn:hover,
.ocr-preview-copy a:hover {
  color: var(--ocr-primary);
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
  font-size: 0.84rem;
  font-weight: 800;
}

.status-text {
  margin: 0;
  color: var(--ocr-text-muted);
  font-size: 0.83rem;
  line-height: 1.7;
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
  min-height: 2.65rem;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 800;
  letter-spacing: -0.01em;
  padding: 0.58rem 0.96rem;
  cursor: pointer;
  transition:
    transform 180ms ease,
    box-shadow 180ms ease,
    border-color 180ms ease,
    background-color 180ms ease,
    color 180ms ease,
    opacity 180ms ease;
}

.btn-primary,
.primary-ocr-btn {
  border: 1px solid var(--ocr-primary-strong);
  background: linear-gradient(135deg, #60a5fa 0%, #3b82f6 38%, #2563eb 100%);
  color: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.26),
    0 14px 26px rgba(37, 99, 235, 0.2);
}

.btn-secondary,
.secondary-ocr-btn {
  border: 1px solid rgba(203, 213, 225, 0.95);
  background: rgba(255, 255, 255, 0.92);
  color: var(--ocr-text);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 10px 22px rgba(148, 163, 184, 0.1);
}

.btn-primary:hover:not(:disabled),
.btn-secondary:hover:not(:disabled),
.primary-ocr-btn:hover:not(:disabled),
.secondary-ocr-btn:hover:not(:disabled),
.ocr-inline-upload:hover:not(.is-disabled) {
  transform: translateY(-1px);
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
  padding: 0.72rem 0.86rem;
  border-radius: 18px;
  border: 1px solid rgba(254, 202, 202, 0.92);
  background: rgba(254, 242, 242, 0.9);
  color: var(--ocr-danger);
  font-size: 0.82rem;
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
  border-radius: 22px;
  border: 1px solid rgba(203, 213, 225, 0.95);
  background: rgba(255, 255, 255, 0.98);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 12px 26px rgba(148, 163, 184, 0.08);
  padding: 1rem 1.05rem;
  color: #334155;
  font-size: 0.92rem;
  line-height: 1.9;
}

.exam-subjective-input:focus {
  outline: 2px solid rgba(96, 165, 250, 0.28);
  border-color: #60a5fa;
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
    padding: 0.88rem;
  }
}
</style>
