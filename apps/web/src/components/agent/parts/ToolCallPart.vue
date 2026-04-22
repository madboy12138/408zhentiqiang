<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  part: {
    type: Object,
    required: true
  }
})

const expanded = ref(false)

const statusText = computed(() => {
  if (props.part.status === 'running') return '执行中...'
  if (props.part.status === 'error') return '执行失败'
  return props.part.duration_ms !== undefined ? `${props.part.duration_ms}ms` : '已完成'
})

function pretty(value) {
  if (value === undefined || value === null || value === '') return ''
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}
</script>

<template>
  <section class="tool-call-part" :data-status="part.status || 'running'">
    <button type="button" class="tool-summary" @click="expanded = !expanded">
      <span class="tool-icon">Tool</span>
      <span>调用了 <code>{{ part.name }}</code></span>
      <span class="tool-status">{{ statusText }}</span>
    </button>

    <div v-if="expanded" class="tool-detail">
      <section v-if="pretty(part.arguments)">
        <p>arguments</p>
        <pre>{{ pretty(part.arguments) }}</pre>
      </section>
      <section v-if="pretty(part.result)">
        <p>result</p>
        <pre>{{ pretty(part.result) }}</pre>
      </section>
      <section v-if="pretty(part.error)">
        <p>error</p>
        <pre>{{ pretty(part.error) }}</pre>
      </section>
    </div>
  </section>
</template>

<style scoped>
.tool-call-part {
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 8px;
  background: #f8fafc;
  overflow: hidden;
}

.tool-call-part[data-status='error'] {
  border-color: rgba(239, 68, 68, 0.22);
  background: #fef2f2;
}

.tool-summary {
  width: 100%;
  min-height: 2.25rem;
  display: flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.55rem 0.65rem;
  border: 0;
  background: transparent;
  color: #334155;
  font: inherit;
  font-size: 0.84rem;
  text-align: left;
  cursor: pointer;
}

.tool-icon {
  display: inline-flex;
  align-items: center;
  min-height: 1.45rem;
  padding: 0 0.42rem;
  border-radius: 999px;
  background: #e0f2fe;
  color: #075985;
  font-size: 0.72rem;
  font-weight: 800;
}

.tool-status {
  margin-left: auto;
  color: #64748b;
  font-size: 0.78rem;
}

code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

.tool-detail {
  display: grid;
  gap: 0.55rem;
  padding: 0 0.65rem 0.65rem;
}

.tool-detail section {
  min-width: 0;
}

.tool-detail p {
  margin: 0 0 0.2rem;
  color: #64748b;
  font-size: 0.72rem;
  font-weight: 800;
  text-transform: uppercase;
}

.tool-detail pre {
  max-height: 320px;
  overflow: auto;
  margin: 0;
  padding: 0.65rem;
  border-radius: 8px;
  background: #0f172a;
  color: #e2e8f0;
  font-size: 0.78rem;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
