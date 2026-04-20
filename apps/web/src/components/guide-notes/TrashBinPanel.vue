<script setup>
import { computed } from 'vue'

const props = defineProps({
  items: {
    type: Array,
    default: () => []
  },
  open: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close', 'restore', 'purge'])

const formattedItems = computed(() => {
  return props.items.map((item) => ({
    id: item.id,
    blockId: item.blockId,
    kind: item.kind,
    markdown: item.userOverride?.markdown || '',
    deletedAt: item.deletedAt,
    deletedLabel: item.deletedAt
      ? new Date(item.deletedAt).toLocaleString('zh-CN', { hour12: false })
      : ''
  }))
})
</script>

<template>
  <aside v-if="open" class="trash-bin-overlay" role="dialog" aria-label="回收站">
    <div class="trash-bin-panel">
      <header class="trash-bin-header">
        <div>
          <h3>回收站</h3>
          <p>已删除的个人块保留 30 天，可一键还原。</p>
        </div>
        <button type="button" class="close-btn" @click="emit('close')" aria-label="关闭回收站">×</button>
      </header>

      <ul v-if="formattedItems.length" class="trash-list">
        <li v-for="item in formattedItems" :key="item.id" class="trash-item">
          <div class="trash-meta">
            <span class="trash-pill">{{ item.kind === 'insert' ? '自定义插入' : '改写块' }}</span>
            <span class="trash-time">{{ item.deletedLabel }}</span>
          </div>
          <pre class="trash-preview">{{ item.markdown.slice(0, 260) || '(空内容)' }}</pre>
          <div class="trash-actions">
            <button type="button" class="restore-btn" @click="emit('restore', item.id)">还原</button>
          </div>
        </li>
      </ul>

      <div v-else class="trash-empty">
        <p>回收站为空。</p>
      </div>

      <footer v-if="formattedItems.length" class="trash-footer">
        <button type="button" class="purge-btn" @click="emit('purge')">清理 30 天前的记录</button>
      </footer>
    </div>
  </aside>
</template>

<style scoped>
.trash-bin-overlay {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: stretch;
  justify-content: flex-end;
}

.trash-bin-panel {
  width: min(28rem, 92vw);
  background: #ffffff;
  padding: 1.4rem 1.45rem;
  overflow: auto;
  display: grid;
  gap: 1rem;
  grid-template-rows: auto 1fr auto;
  box-shadow: -20px 0 48px -24px rgba(15, 23, 42, 0.4);
}

.trash-bin-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.trash-bin-header h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.1rem;
}

.trash-bin-header p {
  margin: 0.15rem 0 0;
  color: #64748b;
  font-size: 0.84rem;
}

.close-btn {
  border: 0;
  background: transparent;
  color: #64748b;
  font-size: 1.4rem;
  line-height: 1;
  cursor: pointer;
}

.close-btn:hover {
  color: #0f172a;
}

.trash-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 0.8rem;
}

.trash-item {
  padding: 0.85rem 0.9rem;
  border-radius: 14px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: rgba(248, 250, 252, 0.8);
  display: grid;
  gap: 0.45rem;
}

.trash-meta {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
}

.trash-pill {
  padding: 0.15rem 0.52rem;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.14);
  color: #1d4ed8;
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.trash-time {
  font-size: 0.76rem;
  color: #64748b;
}

.trash-preview {
  margin: 0;
  padding: 0.5rem 0.65rem;
  max-height: 8rem;
  overflow: auto;
  background: #ffffff;
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.24);
  font-family: 'SF Mono', Menlo, Consolas, monospace;
  font-size: 0.78rem;
  color: #334155;
  white-space: pre-wrap;
  word-break: break-word;
}

.trash-actions {
  display: inline-flex;
  justify-content: flex-end;
}

.restore-btn {
  padding: 0.32rem 0.85rem;
  border-radius: 999px;
  border: 1px solid rgba(37, 99, 235, 0.4);
  background: rgba(37, 99, 235, 0.1);
  color: #1d4ed8;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}

.restore-btn:hover {
  background: rgba(37, 99, 235, 0.2);
}

.trash-empty {
  padding: 1.5rem 1rem;
  color: #64748b;
  text-align: center;
}

.trash-footer {
  display: flex;
  justify-content: flex-end;
}

.purge-btn {
  padding: 0.4rem 0.9rem;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.4);
  background: transparent;
  color: #475569;
  font-size: 0.78rem;
  cursor: pointer;
}

.purge-btn:hover {
  background: rgba(226, 232, 240, 0.6);
}
</style>
