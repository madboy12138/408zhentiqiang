<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../../../composables/useMarkdownRuntime'

const props = defineProps({
  text: {
    type: String,
    default: ''
  }
})

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const renderedHtml = ref('')
let frameId = 0

const sourceText = computed(() => String(props.text || ''))

function scheduleRender() {
  if (frameId) return
  frameId = window.requestAnimationFrame(() => {
    frameId = 0
    renderedHtml.value = renderMarkdown(sourceText.value)
  })
}

onMounted(() => {
  renderedHtml.value = renderMarkdown(sourceText.value)
  void ensureMarkdownRuntime().then(scheduleRender)
})

onBeforeUnmount(() => {
  if (frameId) {
    window.cancelAnimationFrame(frameId)
    frameId = 0
  }
})

watch(sourceText, scheduleRender)
</script>

<template>
  <div class="markdown-part markdown-content" v-html="renderedHtml"></div>
</template>

<style scoped>
.markdown-part {
  color: #0f172a;
  font-size: 0.94rem;
  line-height: 1.68;
  overflow-wrap: anywhere;
}

.markdown-part :deep(p) {
  margin: 0 0 0.72rem;
}

.markdown-part :deep(p:last-child) {
  margin-bottom: 0;
}

.markdown-part :deep(pre) {
  overflow-x: auto;
  margin: 0.75rem 0;
  padding: 0.75rem;
  border-radius: 8px;
  background: #0f172a;
  color: #e2e8f0;
  font-size: 0.86rem;
}

.markdown-part :deep(code:not(pre code)) {
  padding: 0.08rem 0.28rem;
  border-radius: 6px;
  background: #f1f5f9;
  color: #0f172a;
}

.markdown-part :deep(.katex-display) {
  overflow-x: auto;
  overflow-y: hidden;
  padding: 0.3rem 0;
}

.markdown-part :deep(.markdown-table-wrap) {
  overflow-x: auto;
  margin: 0.75rem 0;
}

.markdown-part :deep(.markdown-table) {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.88rem;
}

.markdown-part :deep(.markdown-table th),
.markdown-part :deep(.markdown-table td) {
  padding: 0.45rem 0.5rem;
  border: 1px solid #e2e8f0;
}
</style>
