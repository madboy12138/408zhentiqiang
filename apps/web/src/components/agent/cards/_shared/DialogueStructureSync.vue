<script setup>
const props = defineProps({
  label: {
    type: String,
    default: '✨ Agent 推断'
  },
  disabled: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['clear'])
</script>

<template>
  <button
    type="button"
    class="sync-chip"
    :disabled="disabled"
    aria-label="清除 Agent 推断标记"
    @click.stop="emit('clear')"
  >
    {{ props.label }}
  </button>
</template>

<style scoped>
.sync-chip {
  display: inline-flex;
  align-items: center;
  min-height: 1.45rem;
  width: fit-content;
  padding: 0 0.45rem;
  border: 1px solid rgba(37, 99, 235, 0.16);
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 0.72rem;
  font-weight: 750;
  cursor: pointer;
}

.sync-chip:disabled {
  cursor: default;
  opacity: 0.72;
}
</style>
