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
</style>
