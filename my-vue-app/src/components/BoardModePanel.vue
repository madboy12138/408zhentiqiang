<script setup>
/**
 * BoardModePanel
 * 顶部模式说明与年份选择面板容器。
 */
import YearSegmentedPicker from './YearSegmentedPicker.vue'

const props = defineProps({
  viewMode: {
    type: String,
    default: 'year'
  },
  years: {
    type: Array,
    required: true
  },
  selectedYear: {
    type: Number,
    required: true
  }
})

const emit = defineEmits(['update:selectedYear'])

function updateSelectedYear(nextYear) {
  emit('update:selectedYear', nextYear)
}
</script>

<template>
  <Transition name="fade-switch" mode="out-in">
    <section v-if="viewMode === 'year'" key="year-mode" class="mode-panel year-panel">
      <YearSegmentedPicker :years="years" :model-value="selectedYear" @update:model-value="updateSelectedYear" />
    </section>

    <section v-else-if="viewMode === 'special'" key="knowledge-mode" class="mode-panel knowledge-tip">
      <p>专项刷题：学科选择、知识点目录与题目矩阵联动。</p>
    </section>

    <section v-else-if="viewMode === 'wrong'" key="wrong-mode" class="mode-panel knowledge-tip">
      <p>错题多刷：按学科分组查看已收录错题。</p>
    </section>
  </Transition>
</template>

<style scoped>
.mode-panel,
.year-panel {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 0.52rem 0.62rem;
}

.year-panel {
  background: transparent;
  border: none;
  border-radius: 0;
  padding: 0.18rem 0;
}

.knowledge-tip {
  color: #475569;
  font-size: 0.9rem;
}

.knowledge-tip p {
  margin: 0;
}
</style>
