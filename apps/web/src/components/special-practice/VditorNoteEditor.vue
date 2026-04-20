<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Vditor from 'vditor'
import 'vditor/dist/index.css'
import { uploadNoteImage } from '../../repositories/userNoteRepository'

const props = defineProps({
  content: { type: String, default: '' },
  placeholder: { type: String, default: '' }
})

const emit = defineEmits(['update:content', 'ready'])

const containerRef = ref(null)
let instance = null
let lastEmitted = ''

function handleUpload(files) {
  // Vditor 期望 handler 自行完成上传 + 插入；返回 null 表示正常流程，返回字符串表示错误。
  const file = Array.isArray(files) ? files[0] : files
  if (!file) return Promise.resolve(null)
  return uploadNoteImage(file)
    .then((payload) => {
      const markdown = payload?.markdown
      if (markdown && instance) {
        instance.insertValue(`\n${markdown}\n`)
      }
      return null
    })
    .catch((error) => {
      const message = error?.message || '图片上传失败'
      return message
    })
}

onMounted(() => {
  if (!containerRef.value) return
  instance = new Vditor(containerRef.value, {
    mode: 'ir',
    height: '100%',
    cache: { enable: false },
    placeholder: props.placeholder,
    toolbar: [
      'emoji', 'headings', 'bold', 'italic', 'strike',
      '|',
      'list', 'ordered-list', 'check', 'outdent', 'indent',
      '|',
      'quote', 'line', 'code', 'inline-code',
      '|',
      'upload', 'table',
      '|',
      'undo', 'redo'
    ],
    preview: {
      math: { engine: 'KaTeX' }
    },
    upload: {
      accept: 'image/png,image/jpeg,image/webp,image/gif',
      max: 5 * 1024 * 1024,
      fieldName: 'file',
      handler: handleUpload
    },
    input(value) {
      lastEmitted = value
      emit('update:content', value)
    },
    after() {
      if (props.content) {
        instance.setValue(props.content)
        lastEmitted = props.content
      }
      emit('ready', instance)
    }
  })
})

onBeforeUnmount(() => {
  try {
    instance?.destroy?.()
  } catch {
    /* 兼容 Vditor 内部销毁异常 */
  }
  instance = null
})

watch(
  () => props.content,
  (next) => {
    if (!instance) return
    const value = typeof next === 'string' ? next : ''
    if (value === lastEmitted) return
    instance.setValue(value, true)
    lastEmitted = value
  }
)

function insertSnippet(markdown) {
  if (!instance || !markdown) return
  const text = String(markdown).endsWith('\n') ? String(markdown) : `${markdown}\n`
  instance.insertValue(`\n${text}`)
}

function focus() {
  instance?.focus?.()
}

defineExpose({ insertSnippet, focus })
</script>

<template>
  <div ref="containerRef" class="vditor-note-editor"></div>
</template>

<style scoped>
.vditor-note-editor {
  width: 100%;
  min-height: 24rem;
  height: 100%;
}

.vditor-note-editor :deep(.vditor) {
  border: 0;
  border-radius: var(--learn-radius-md, 16px);
  background: var(--learn-panel-bg-white, #ffffff);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC',
    'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
}

.vditor-note-editor :deep(.vditor-toolbar) {
  padding: 0.5rem 0.55rem;
  background: var(--learn-line-faint, #f8fafc);
  border: 0;
  border-bottom: 1px solid var(--learn-line-muted, rgba(226, 232, 240, 0.9));
  border-radius: var(--learn-radius-md, 16px) var(--learn-radius-md, 16px) 0 0;
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 0;
  overflow: visible;
}

.vditor-note-editor :deep(.vditor-toolbar__item) {
  display: inline-flex;
  margin: 0;
  flex: 0 0 auto;
  overflow: visible;
}

.vditor-note-editor :deep(.vditor-tooltipped) {
  color: var(--learn-text-body, #475569);
  padding: 0.4rem 0.45rem;
  min-width: 2rem;
  min-height: 2rem;
  font-size: 1rem;
  border-radius: 8px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.vditor-note-editor :deep(.vditor-toolbar svg) {
  width: 1.2rem;
  height: 1.2rem;
}

.vditor-note-editor :deep(.vditor-tooltipped:hover) {
  background: rgba(37, 99, 235, 0.08);
  color: var(--learn-primary-strong, #1d4ed8);
}

.vditor-note-editor :deep(.vditor-menu--current .vditor-tooltipped),
.vditor-note-editor :deep(.vditor-menu--current.vditor-tooltipped) {
  background: rgba(37, 99, 235, 0.12);
  color: var(--learn-primary-strong, #1d4ed8);
}

.vditor-note-editor :deep(.vditor-toolbar__divider) {
  margin: 0 0.4rem;
  height: 1.35rem;
  width: 1px;
  flex: 0 0 auto;
  background: var(--learn-line-muted, rgba(148, 163, 184, 0.35));
}

.vditor-note-editor :deep(.vditor-content) {
  background: var(--learn-panel-bg-white, #ffffff);
  border-radius: 0 0 var(--learn-radius-md, 16px) var(--learn-radius-md, 16px);
}

.vditor-note-editor :deep(.vditor-reset) {
  font-family: inherit;
  color: var(--learn-text-strong, #0f172a);
  line-height: 1.78;
  font-size: 0.95rem;
  padding: 1.25rem 1.6rem;
}

.vditor-note-editor :deep(.vditor-reset h1),
.vditor-note-editor :deep(.vditor-reset h2),
.vditor-note-editor :deep(.vditor-reset h3),
.vditor-note-editor :deep(.vditor-reset h4) {
  color: var(--learn-text-strong, #0f172a);
  letter-spacing: -0.01em;
  border-bottom: 0;
}

.vditor-note-editor :deep(.vditor-reset blockquote) {
  border-left: 3px solid var(--learn-primary, #3b82f6);
  background: rgba(59, 130, 246, 0.06);
  color: var(--learn-text-body, #334155);
  border-radius: 0 10px 10px 0;
  padding: 0.6rem 1rem;
  margin: 0.75rem 0;
}

.vditor-note-editor :deep(.vditor-reset code:not(.hljs)) {
  background: var(--learn-line-faint, #f1f5f9);
  color: var(--learn-text-body, #334155);
  padding: 0.1rem 0.35rem;
  border-radius: 6px;
  font-size: 0.88em;
}

.vditor-note-editor :deep(.vditor-reset pre) {
  background: var(--learn-line-faint, #f8fafc);
  border: 1px solid var(--learn-line-muted, rgba(226, 232, 240, 0.9));
  border-radius: 12px;
}

.vditor-note-editor :deep(.vditor-reset table) {
  border-collapse: collapse;
  border: 1px solid var(--learn-line-muted, rgba(226, 232, 240, 0.9));
}

.vditor-note-editor :deep(.vditor-reset table th),
.vditor-note-editor :deep(.vditor-reset table td) {
  border: 1px solid var(--learn-line-muted, rgba(226, 232, 240, 0.9));
  padding: 0.5rem 0.85rem;
}

.vditor-note-editor :deep(.vditor-reset table th) {
  background: var(--learn-line-faint, #f8fafc);
}

.vditor-note-editor :deep(.vditor-ir__marker),
.vditor-note-editor :deep(.vditor-ir__node .vditor-ir__marker) {
  color: var(--learn-text-soft, #94a3b8);
}

.vditor-note-editor :deep(.vditor-counter) {
  display: none;
}

.vditor-note-editor :deep(.vditor-ir[placeholder]:empty::before) {
  color: var(--learn-text-soft, #94a3b8);
  font-style: normal;
}

@media (max-width: 820px) {
  .vditor-note-editor :deep(.vditor-toolbar) {
    flex-wrap: wrap;
    row-gap: 0.35rem;
  }
}
</style>
