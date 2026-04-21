<script setup>
import { computed, ref, toRef, watch } from 'vue'
import { useNoteSearch } from '../../composables/notes/useNoteSearch'

const props = defineProps({
  examCode: {
    type: String,
    required: true
  },
  keyword: {
    type: String,
    default: ''
  },
  pointTitleLookup: {
    type: Function,
    default: null
  }
})

const emit = defineEmits(['pick'])

const examCodeRef = toRef(props, 'examCode')
const keywordRef = toRef(props, 'keyword')

const { hits, total, loadState, error, retry } = useNoteSearch({
  examCode: examCodeRef,
  keyword: keywordRef
})

const isExpanded = ref(true)

const isActive = computed(() => Boolean(keywordRef.value.trim()))

watch(isActive, (next) => {
  if (next) isExpanded.value = true
})

function formatTime(ms) {
  if (!ms) return ''
  try {
    const date = new Date(Number(ms))
    const y = date.getFullYear()
    const m = String(date.getMonth() + 1).padStart(2, '0')
    const d = String(date.getDate()).padStart(2, '0')
    return `${y}-${m}-${d}`
  } catch {
    return ''
  }
}

function resolvePointTitle(pointId) {
  if (typeof props.pointTitleLookup === 'function') {
    const title = props.pointTitleLookup(pointId)
    if (title) return title
  }
  return pointId
}

function toggleExpanded() {
  isExpanded.value = !isExpanded.value
}

function handlePick(hit) {
  emit('pick', {
    pointId: hit.pointId,
    updatedAt: hit.updatedAt
  })
}
</script>

<template>
  <section v-if="isActive" class="note-search-hits" :class="`state-${loadState}`">
    <header class="hits-header">
      <button type="button" class="hits-toggle" @click="toggleExpanded">
        <span class="hits-title">笔记内容命中</span>
        <span v-if="loadState === 'ready'" class="hits-count">{{ total }}</span>
        <span v-else-if="loadState === 'loading'" class="hits-count is-muted">搜索中…</span>
        <span v-else-if="loadState === 'error'" class="hits-count is-danger">失败</span>
        <svg class="hits-chevron" :class="{ 'is-expanded': isExpanded }" viewBox="0 0 16 16" aria-hidden="true">
          <path d="M6 4l4 4-4 4" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none" />
        </svg>
      </button>
    </header>

    <Transition name="hits-collapse">
      <div v-show="isExpanded" class="hits-body">
        <div v-if="loadState === 'error'" class="hits-error">
          <p>{{ error || '笔记搜索失败，请稍后再试。' }}</p>
          <button type="button" class="hits-retry" @click="retry">重试</button>
        </div>

        <div v-else-if="loadState === 'ready' && hits.length === 0" class="hits-empty">
          没有命中笔记内容。
        </div>

        <ul v-else-if="hits.length > 0" class="hits-list">
          <li v-for="hit in hits" :key="hit.pointId">
            <button type="button" class="hit-item" @click="handlePick(hit)">
              <div class="hit-row">
                <span class="hit-title">{{ resolvePointTitle(hit.pointId) }}</span>
                <span class="hit-date">{{ formatTime(hit.updatedAt) }}</span>
              </div>
              <div class="hit-snippet" v-html="hit.snippetHtml"></div>
              <div class="hit-code">{{ hit.pointId }}</div>
            </button>
          </li>
        </ul>
      </div>
    </Transition>
  </section>
</template>

<style scoped>
.note-search-hits {
  border-radius: 14px;
  border: 1px solid var(--learn-line-muted, rgba(226, 232, 240, 0.9));
  background: var(--learn-panel-bg-solid, #ffffff);
  overflow: hidden;
}

.hits-header {
  display: flex;
}

.hits-toggle {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.6rem 0.75rem;
  border: 0;
  background: var(--learn-line-faint, #f8fafc);
  color: var(--learn-text-strong, #0f172a);
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 600;
}

.hits-toggle:hover {
  background: rgba(37, 99, 235, 0.06);
}

.hits-title {
  flex: 1;
  text-align: left;
}

.hits-count {
  display: inline-flex;
  min-width: 1.4rem;
  height: 1.4rem;
  padding: 0 0.45rem;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.12);
  color: var(--learn-primary-strong, #1d4ed8);
  font-size: 0.72rem;
  font-weight: 700;
}

.hits-count.is-muted {
  background: var(--learn-line-muted, #e2e8f0);
  color: var(--learn-text-body, #475569);
}

.hits-count.is-danger {
  background: rgba(220, 38, 38, 0.12);
  color: #b91c1c;
}

.hits-chevron {
  width: 0.85rem;
  height: 0.85rem;
  transition: transform 0.2s ease;
  color: var(--learn-text-muted, #64748b);
}

.hits-chevron.is-expanded {
  transform: rotate(90deg);
}

.hits-body {
  border-top: 1px solid var(--learn-line-muted, rgba(226, 232, 240, 0.9));
  max-height: 24rem;
  overflow-y: auto;
}

.hits-error,
.hits-empty {
  padding: 0.85rem 0.9rem;
  font-size: 0.8rem;
  color: var(--learn-text-muted, #64748b);
}

.hits-error p {
  margin: 0 0 0.5rem;
}

.hits-retry {
  border: 1px solid var(--learn-line-muted, rgba(226, 232, 240, 0.9));
  background: transparent;
  color: var(--learn-primary-strong, #1d4ed8);
  font-size: 0.75rem;
  padding: 0.3rem 0.7rem;
  border-radius: 999px;
  cursor: pointer;
}

.hits-list {
  list-style: none;
  margin: 0;
  padding: 0.35rem 0;
}

.hit-item {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  padding: 0.6rem 0.85rem;
  border: 0;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.hit-item:hover {
  background: rgba(37, 99, 235, 0.06);
}

.hit-row {
  display: flex;
  align-items: baseline;
  gap: 0.5rem;
}

.hit-title {
  flex: 1;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--learn-text-strong, #0f172a);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hit-date {
  font-size: 0.68rem;
  color: var(--learn-text-soft, #94a3b8);
  font-variant-numeric: tabular-nums;
}

.hit-snippet {
  font-size: 0.78rem;
  color: var(--learn-text-body, #475569);
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-word;
}

.hit-snippet :deep(.match-highlight) {
  color: var(--learn-primary, #2563eb);
  font-weight: 700;
}

.hit-code {
  font-size: 0.68rem;
  color: var(--learn-text-soft, #94a3b8);
  font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
}

.hits-collapse-enter-active,
.hits-collapse-leave-active {
  transition: max-height 0.2s ease, opacity 0.2s ease;
  max-height: 24rem;
  opacity: 1;
  overflow: hidden;
}

.hits-collapse-enter-from,
.hits-collapse-leave-to {
  max-height: 0;
  opacity: 0;
}
</style>
