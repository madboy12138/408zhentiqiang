<script setup>
const props = defineProps({
  actions: {
    type: Array,
    default: () => []
  },
  messageText: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['close'])

async function handleAction(action) {
  if (!action?.enabled) return
  if (action.action_id === 'close_inline') {
    emit('close')
    return
  }
  if (action.action_id === 'copy_answer' && typeof navigator !== 'undefined' && navigator.clipboard) {
    await navigator.clipboard.writeText(String(props.messageText || ''))
  }
}
</script>

<template>
  <div class="followup-actions">
    <button
      v-for="action in actions"
      :key="action.action_id"
      type="button"
      class="followup-btn"
      :disabled="!action.enabled"
      :title="action.enabled ? action.label : (action.reason || '即将上线')"
      @click="handleAction(action)"
    >
      {{ action.label }}
    </button>
  </div>
</template>

<style scoped>
.followup-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.followup-btn {
  min-height: 2.1rem;
  padding: 0 0.68rem;
  border: 1px solid rgba(37, 99, 235, 0.18);
  border-radius: 8px;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
}

.followup-btn:disabled {
  cursor: not-allowed;
  color: #64748b;
  background: #f8fafc;
  border-color: rgba(148, 163, 184, 0.2);
}
</style>
