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
  gap: 0.46rem;
  flex-shrink: 0;
  min-height: 2.45rem;
  padding: 0.54rem 0.86rem 0.54rem 0.62rem;
  border: 1px solid rgba(96, 165, 250, 0.5);
  border-radius: 8px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(239, 246, 255, 0.95) 100%);
  color: #0f172a;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 12px 24px rgba(37, 99, 235, 0.12);
  cursor: pointer;
  font-size: 0.875rem;
  font-weight: 800;
  line-height: 1;
  letter-spacing: 0;
  white-space: nowrap;
  transition:
    border-color 0.18s ease,
    background 0.18s ease,
    color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.learning-back-button:hover {
  border-color: rgba(37, 99, 235, 0.74);
  background: linear-gradient(180deg, #ffffff 0%, #dbeafe 100%);
  color: #1d4ed8;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.96),
    0 14px 26px rgba(37, 99, 235, 0.16);
  transform: translateY(-1px);
}

.learning-back-button:focus-visible {
  border-color: #2563eb;
  outline: 3px solid rgba(37, 99, 235, 0.26);
  outline-offset: 2px;
}

.learning-back-button__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.32rem;
  height: 1.32rem;
  border: 1px solid rgba(37, 99, 235, 0.22);
  border-radius: 6px;
  background: rgba(37, 99, 235, 0.12);
  color: #1d4ed8;
  flex-shrink: 0;
  transition:
    background-color 0.18s ease,
    border-color 0.18s ease,
    transform 0.18s ease;
}

.learning-back-button__icon svg {
  width: 0.95rem;
  height: 0.95rem;
}

.learning-back-button:hover .learning-back-button__icon {
  border-color: rgba(37, 99, 235, 0.42);
  background: rgba(37, 99, 235, 0.18);
  transform: translateX(-1px);
}
</style>
