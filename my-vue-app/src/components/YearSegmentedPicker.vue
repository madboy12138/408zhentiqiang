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
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 10px;
  width: fit-content;
  max-width: 100%;
  margin: 0 auto;
}

.seg-item {
  min-width: 80px;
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
</style>
