<script setup>
defineProps({
  prevText: {
    type: String,
    default: '上一题'
  },
  nextText: {
    type: String,
    default: '下一题'
  },
  progressText: {
    type: String,
    default: ''
  },
  canPrev: {
    type: Boolean,
    default: true
  },
  canNext: {
    type: Boolean,
    default: true
  },
  prevClass: {
    type: [String, Array, Object],
    default: ''
  },
  nextClass: {
    type: [String, Array, Object],
    default: ''
  },
  rootClass: {
    type: [String, Array, Object],
    default: ''
  }
})

defineEmits(['prev', 'next'])
</script>

<template>
  <footer class="review-workspace-nav-footer" :class="rootClass">
    <button type="button" :class="prevClass" :disabled="!canPrev" @click="$emit('prev')">{{ prevText }}</button>
    <span class="review-workspace-nav-progress">{{ progressText }}</span>
    <button type="button" :class="nextClass" :disabled="!canNext" @click="$emit('next')">{{ nextText }}</button>
  </footer>
</template>

<style scoped>
.review-workspace-nav-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.review-workspace-nav-progress {
  color: #64748b;
  font-size: 0.82rem;
  font-weight: 800;
}

@media (max-width: 720px) {
  .review-workspace-nav-footer {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
