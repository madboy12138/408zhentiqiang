<script setup>
/**
 * YearSegmentedPicker
 * 年份分段选择器组件。
 */
import { computed } from 'vue'

const props = defineProps({
  years: {
    type: Array,
    required: true
  },
  modelValue: {
    type: [Number, String],
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])

const safeYears = computed(() => (Array.isArray(props.years) ? props.years : []))

function selectYear(year) {
  if (year === props.modelValue) return
  emit('update:modelValue', year)
}
</script>

<template>
  <div class="segmented" role="tablist" aria-label="选择年份">
    <button
      v-for="year in safeYears"
      :key="year"
      class="seg-item"
      :class="{ active: year === modelValue }"
      type="button"
      role="tab"
      :aria-selected="year === modelValue"
      @click="selectYear(year)"
    >
      {{ year }}
    </button>
  </div>
</template>

<style scoped>
.segmented {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(80px, 1fr));
  gap: 10px;
  width: 100%;
  align-items: stretch;
}

.seg-item {
  width: 100%;
  min-width: 0;
  border: 1px solid #dbe3ee;
  background: #ffffff;
  border-radius: 999px;
  height: 34px;
  padding: 0 0.9rem;
  font-size: 0.82rem;
  font-weight: 500;
  line-height: 1;
  color: #64748b;
  cursor: pointer;
  transition: all 180ms ease;
}

.seg-item:hover {
  border-color: #cbd5e1;
  color: #475569;
}

.seg-item.active {
  border-color: #2563eb;
  background: #2563eb;
  color: #ffffff;
  font-weight: 600;
  box-shadow: 0 4px 10px rgba(37, 99, 235, 0.22);
}

.seg-item:focus-visible {
  outline: 2px solid #60a5fa;
  outline-offset: 2px;
}

@media (max-width: 640px) {
  .segmented {
    grid-template-columns: repeat(auto-fill, minmax(72px, 1fr));
    gap: 8px;
  }
}

@media (max-width: 420px) {
  .segmented {
    grid-template-columns: repeat(auto-fill, minmax(64px, 1fr));
    gap: 6px;
  }

  .seg-item {
    height: 32px;
    padding: 0 0.7rem;
    font-size: 0.8rem;
  }
}
</style>
