<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { requestJson } from '../../services/apiClient'

const props = defineProps({
  examCode: { type: String, required: true },
  pointId: { type: String, required: true },
  pointTitle: { type: String, default: '' }
})

const emit = defineEmits(['close', 'insert'])

const loadState = ref('loading')
const loadError = ref('')
const items = ref([])
const selected = ref(new Set())

const hasSelection = computed(() => selected.value.size > 0)

async function load() {
  loadState.value = 'loading'
  loadError.value = ''
  try {
    const payload = await requestJson('/api/v1/errors/by-point', {
      auth: true,
      query: {
        examCode: props.examCode,
        pointId: props.pointId,
        limit: '20'
      }
    })
    items.value = Array.isArray(payload?.recentErrors) ? payload.recentErrors : []
    loadState.value = 'ready'
  } catch (error) {
    loadState.value = 'error'
    loadError.value = error?.message || '加载错题聚合失败'
  }
}

function toggle(uid) {
  const next = new Set(selected.value)
  if (next.has(uid)) {
    next.delete(uid)
  } else {
    next.add(uid)
  }
  selected.value = next
}

function handleEscape(event) {
  if (event.key === 'Escape') emit('close')
}

function buildSnippet(item) {
  const text = String(item.questionSnippet || '').trim() || '（该题暂无题干摘要）'
  const footer = `—— ${item.year || ''} 年真题 第 ${item.questionId || ''} 题 · 错题聚合`
  return `> ${text}\n>\n> ${footer}`
}

function submit() {
  if (!hasSelection.value) {
    emit('close')
    return
  }
  const snippets = items.value
    .filter((item) => selected.value.has(item.questionUid))
    .map((item) => buildSnippet(item))
  emit('insert', snippets)
}

onMounted(() => {
  window.addEventListener('keydown', handleEscape)
  load()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleEscape)
})
</script>

<template>
  <div class="notes-importer-overlay" role="dialog" aria-modal="true" @click.self="emit('close')">
    <section class="notes-importer learn-glass-panel">
      <header class="notes-importer-header">
        <div>
          <span class="notes-importer-eyebrow">从错题聚合导入</span>
          <h4>{{ pointTitle || pointId }}</h4>
          <p>勾选要摘入笔记的错题，插入后会变成 blockquote 形式的 markdown 片段。</p>
        </div>
        <button type="button" class="notes-importer-close" @click="emit('close')" aria-label="关闭">×</button>
      </header>

      <section v-if="loadState === 'loading'" class="notes-importer-state">
        正在拉取错题聚合…
      </section>

      <section v-else-if="loadState === 'error'" class="notes-importer-state is-error">
        <p>{{ loadError }}</p>
        <button type="button" class="learn-btn learn-btn-subtle" @click="load">重试</button>
      </section>

      <section v-else-if="!items.length" class="notes-importer-state">
        当前知识点下还没有错题可供导入。
      </section>

      <ul v-else class="notes-importer-list">
        <li v-for="item in items" :key="item.questionUid" class="notes-importer-item">
          <label>
            <input
              type="checkbox"
              :checked="selected.has(item.questionUid)"
              @change="toggle(item.questionUid)"
            />
            <div class="notes-importer-item-body">
              <div class="notes-importer-item-meta">
                <span>{{ item.year }} 年</span>
                <span>第 {{ item.questionId }} 题</span>
                <span>错 {{ item.count }} 次</span>
              </div>
              <p class="notes-importer-item-snippet">{{ item.questionSnippet }}</p>
            </div>
          </label>
        </li>
      </ul>

      <footer class="notes-importer-footer">
        <button type="button" class="learn-btn" @click="emit('close')">取消</button>
        <button
          type="button"
          class="learn-btn learn-btn-primary"
          :disabled="!hasSelection"
          @click="submit"
        >
          插入所选（{{ selected.size }}）
        </button>
      </footer>
    </section>
  </div>
</template>

<style scoped>
.notes-importer-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 80;
  padding: 1rem;
}

.notes-importer {
  width: min(32rem, 100%);
  max-height: min(38rem, calc(100vh - 2rem));
  display: flex;
  flex-direction: column;
  padding: 1.1rem 1.2rem 1.05rem;
  gap: 0.9rem;
  background: #ffffff;
  border-radius: 24px;
}

.notes-importer-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
}

.notes-importer-eyebrow {
  display: inline-block;
  color: var(--learn-primary, #1d4ed8);
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  margin-bottom: 0.2rem;
}

.notes-importer-header h4 {
  margin: 0;
  font-size: 1.02rem;
  color: #0f172a;
}

.notes-importer-header p {
  margin: 0.25rem 0 0;
  color: var(--learn-text-body);
  font-size: 0.84rem;
  line-height: 1.65;
}

.notes-importer-close {
  border: 0;
  background: transparent;
  font-size: 1.5rem;
  line-height: 1;
  cursor: pointer;
  color: #94a3b8;
  padding: 0.25rem 0.5rem;
}

.notes-importer-state {
  display: grid;
  gap: 0.6rem;
  padding: 1.5rem 0;
  text-align: center;
  color: var(--learn-text-body);
}

.notes-importer-state.is-error {
  color: #b91c1c;
}

.notes-importer-list {
  list-style: none;
  margin: 0;
  padding: 0.2rem 0;
  overflow-y: auto;
  display: grid;
  gap: 0.55rem;
}

.notes-importer-item label {
  display: flex;
  gap: 0.7rem;
  align-items: flex-start;
  padding: 0.7rem 0.8rem;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid transparent;
  cursor: pointer;
}

.notes-importer-item label:hover {
  border-color: rgba(37, 99, 235, 0.24);
  background: #eff6ff;
}

.notes-importer-item input[type='checkbox'] {
  margin-top: 0.2rem;
}

.notes-importer-item-body {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 0.3rem;
}

.notes-importer-item-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
  font-size: 0.76rem;
  color: var(--learn-text-muted, #64748b);
}

.notes-importer-item-snippet {
  margin: 0;
  color: #0f172a;
  font-size: 0.9rem;
  line-height: 1.65;
  overflow: hidden;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
}

.notes-importer-footer {
  display: flex;
  gap: 0.55rem;
  justify-content: flex-end;
}
</style>
