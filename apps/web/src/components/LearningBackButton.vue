<script setup>
defineProps({
  label: {
    type: String,
    default: '返回'
  }
})

defineEmits(['click'])
</script>

<template>
  <button type="button" class="learning-back-button" @click="$emit('click')">
    <span class="learning-back-button__icon" aria-hidden="true">
      <svg viewBox="0 0 20 20" fill="none">
        <path d="M11.5 5.5L7 10l4.5 4.5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
    </span>
    <span>{{ label }}</span>
  </button>
</template>

<style scoped>
.learning-back-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-shrink: 0;
  height: 28px;
  padding: 0 10px 0 6px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #667085;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  transition: all 0.2s ease;
}

.learning-back-button:hover {
  background: #f3f4f6;
  color: #1f2937;
}

.learning-back-button:focus-visible {
  outline: 2px solid #4f80ff;
  outline-offset: 2px;
}

.learning-back-button__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  color: currentColor;
  flex-shrink: 0;
  transition: transform 0.2s ease;
}

.learning-back-button__icon svg {
  width: 14px;
  height: 14px;
}

.learning-back-button:hover .learning-back-button__icon {
  transform: translateX(-3px);
}
</style>
