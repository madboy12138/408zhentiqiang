<script setup>
/**
 * BoardModePanel
 * 刷题工作区模式说明与年份选择面板容器。
 */
import YearSegmentedPicker from './YearSegmentedPicker.vue'

const props = defineProps({
  workspaceMode: {
    type: String,
    default: 'practice'
  },
  practiceMode: {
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
  },
  yearsLoading: {
    type: Boolean,
    default: false
  },
  yearsErrorText: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:selectedYear', 'update:practiceMode', 'retry-years'])

function updateSelectedYear(nextYear) {
  emit('update:selectedYear', nextYear)
}

function updatePracticeMode(nextMode) {
  const normalizedMode = nextMode === 'special' || nextMode === 'mockExam' ? nextMode : 'year'
  emit('update:practiceMode', normalizedMode)
}

function retryYears() {
  emit('retry-years')
}
</script>

<template>
  <Transition name="fade-switch" mode="out-in">
    <section v-if="workspaceMode === 'practice'" key="practice-mode" class="mode-panel practice-panel">
      <div class="practice-switch" role="tablist" aria-label="刷题模式">
        <button
          type="button"
          :class="{ active: practiceMode === 'year' }"
          role="tab"
          :aria-selected="practiceMode === 'year'"
          @click="updatePracticeMode('year')"
        >
          年份真题
        </button>
        <button
          type="button"
          :class="{ active: practiceMode === 'special' }"
          role="tab"
          :aria-selected="practiceMode === 'special'"
          @click="updatePracticeMode('special')"
        >
          专项刷题
        </button>
        <button
          type="button"
          :class="{ active: practiceMode === 'mockExam' }"
          role="tab"
          :aria-selected="practiceMode === 'mockExam'"
          @click="updatePracticeMode('mockExam')"
        >
          模拟考试
        </button>
      </div>

      <section v-if="practiceMode === 'year'" class="year-panel">
        <div v-if="yearsLoading && years.length === 0" class="year-request-state loading">
          <strong>正在加载年份目录...</strong>
          <p>先把可切换的年份取回来，随后题目列表会继续按年份加载。</p>
        </div>

        <div v-else-if="yearsErrorText && years.length === 0" class="year-request-state error">
          <div>
            <strong>年份目录加载失败</strong>
            <p>{{ yearsErrorText }}</p>
          </div>
          <button type="button" class="retry-btn" @click="retryYears">重新获取</button>
        </div>

        <template v-else>
          <div v-if="yearsLoading" class="year-inline-tip info">正在同步年份目录，先保留当前列表。</div>
          <div v-else-if="yearsErrorText" class="year-inline-tip warn">
            <span>年份目录刷新失败，先继续使用当前年份列表。</span>
            <button type="button" class="inline-action" @click="retryYears">重试</button>
          </div>
          <YearSegmentedPicker :years="years" :model-value="selectedYear" @update:model-value="updateSelectedYear" />
        </template>
      </section>

      <section v-else-if="practiceMode === 'special'" class="knowledge-tip">
        <p>专项刷题：学科选择、知识点目录与题目矩阵联动。</p>
      </section>

      <section v-else class="knowledge-tip">
        <p>模拟考试：按年份整卷限时作答，支持恢复进度、自动保存和交卷后查看报告。</p>
      </section>
    </section>

    <section v-else-if="workspaceMode === 'wrongBook'" key="wrong-book-mode" class="mode-panel knowledge-tip">
      <p>错题本：按学科分组查看已收录题目，集中回刷和复盘。</p>
    </section>
  </Transition>
</template>

<style scoped>
.mode-panel,
.practice-panel,
.year-panel {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 0.52rem 0.62rem;
}

.practice-panel {
  display: grid;
  gap: 0.6rem;
}

.year-panel {
  background: transparent;
  border: none;
  border-radius: 0;
  padding: 0;
}

.practice-switch {
  display: inline-flex;
  align-items: center;
  gap: 0.22rem;
  padding: 0.22rem;
  width: fit-content;
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
}

.practice-switch button {
  border: none;
  background: transparent;
  color: #475569;
  border-radius: 999px;
  padding: 0.38rem 0.92rem;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.2s ease;
}

.practice-switch button:hover {
  background: #eef2ff;
  color: #334155;
}

.practice-switch button.active {
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow: 0 6px 14px rgba(37, 99, 235, 0.2);
}

.year-request-state,
.year-inline-tip {
  border-radius: 12px;
  border: 1px solid #dbe3ee;
  background: #ffffff;
  padding: 0.75rem 0.9rem;
}

.year-request-state {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.9rem;
}

.year-request-state strong,
.year-inline-tip {
  color: #0f172a;
}

.year-request-state p {
  margin: 0.22rem 0 0;
  color: #64748b;
  font-size: 0.84rem;
  line-height: 1.55;
}

.year-request-state.loading {
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
}

.year-request-state.error {
  border-color: #fecaca;
  background: #fff7f7;
}

.year-inline-tip {
  margin-bottom: 0.55rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  color: #475569;
  font-size: 0.84rem;
}

.year-inline-tip.info {
  border-color: #dbeafe;
  background: #f8fbff;
}

.year-inline-tip.warn {
  border-color: #fde68a;
  background: #fffbeb;
}

.retry-btn,
.inline-action {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #1e293b;
  border-radius: 999px;
  cursor: pointer;
  font-size: 0.78rem;
  font-weight: 700;
}

.retry-btn {
  padding: 0.52rem 0.86rem;
}

.inline-action {
  padding: 0.32rem 0.66rem;
}

.knowledge-tip {
  color: #475569;
  font-size: 0.9rem;
}

.knowledge-tip p {
  margin: 0;
}

@media (max-width: 640px) {
  .year-request-state {
    flex-direction: column;
    align-items: flex-start;
  }

  .year-inline-tip {
    flex-direction: column;
    align-items: flex-start;
  }

  .practice-switch {
    width: 100%;
    justify-content: space-between;
  }

  .practice-switch button {
    flex: 1;
    text-align: center;
  }
}

@media (max-width: 420px) {
  .mode-panel,
  .practice-panel {
    padding: 0.48rem 0.54rem;
  }

  .inline-action {
    align-self: flex-start;
  }
}
</style>
