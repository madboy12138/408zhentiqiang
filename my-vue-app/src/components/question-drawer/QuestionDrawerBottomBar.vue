<script setup>
/**
 * QuestionDrawerBottomBar
 * 抽屉底部操作条，负责上一题、提交、下一题与进度展示。
 */
import { ref, watch } from 'vue'

const props = defineProps({
  hasPrev: {
    type: Boolean,
    default: false
  },
  drawerStatusToneClass: {
    type: String,
    default: 'tone-unseen'
  },
  progressText: {
    type: String,
    default: '0/0'
  },
  isSubmitted: {
    type: Boolean,
    default: false
  },
  isSubmitDisabled: {
    type: Boolean,
    default: true
  },
  nextActionText: {
    type: String,
    default: '下一题'
  },
  submitText: {
    type: String,
    default: '提交答案'
  }
})

const emit = defineEmits(['prev', 'submit', 'next'])
const nextActionBtnRef = ref(null)

watch(
  () => props.isSubmitted,
  (next, prev) => {
    if (!next || prev === next) return
    requestAnimationFrame(() => {
      nextActionBtnRef.value?.focus()
    })
  }
)
</script>

<template>
  <div class="bottom-action-bar">
    <button class="nav-btn" :class="drawerStatusToneClass" :disabled="!hasPrev" @click="emit('prev')">上一题</button>
    <span class="progress-text">{{ progressText }}</span>
    <div class="right-actions">
      <button v-if="!isSubmitted" class="primary" :disabled="isSubmitDisabled" @click="emit('submit')">{{ submitText }}</button>
      <button v-else ref="nextActionBtnRef" class="nav-btn" :class="drawerStatusToneClass" @click="emit('next')">{{ nextActionText }}</button>
    </div>
  </div>
</template>

<style scoped>
.bottom-action-bar {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 12;
  height: 72px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
  padding: 0.75rem 1rem;
  background: rgba(255, 255, 255, 0.97);
  border-top: 1px solid #e2e8f0;
  backdrop-filter: blur(4px);
  box-shadow: 0 -10px 24px rgba(15, 23, 42, 0.08);
}

.progress-text {
  color: #475569;
  font-size: 0.86rem;
  font-weight: 600;
}

.nav-btn {
  border: 1px solid #cbd5e1;
  background: #fff;
  color: #0f172a;
  border-radius: 8px;
  padding: 0.45rem 0.75rem;
  font-size: 0.84rem;
  cursor: pointer;
}

.nav-btn.tone-learned {
  border-color: #86efac;
  background: var(--status-learned-bg);
  color: var(--status-learned-text);
}

.nav-btn.tone-fuzzy {
  border-color: #fdba74;
  background: var(--status-fuzzy-bg);
  color: var(--status-fuzzy-text);
}

.nav-btn.tone-wrong {
  border-color: #fca5a5;
  background: var(--status-wrong-bg);
  color: var(--status-wrong-text);
}

.nav-btn:disabled {
  color: #94a3b8;
  border-color: #e2e8f0;
  cursor: not-allowed;
}

.right-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
}

.primary {
  border-radius: 8px;
  padding: 0.4rem 0.75rem;
  font-size: 0.86rem;
  cursor: pointer;
  border: 1px solid #2563eb;
  background: #2563eb;
  color: #fff;
}

.primary:disabled {
  border-color: #bfdbfe;
  background: #bfdbfe;
  color: #eff6ff;
  cursor: not-allowed;
}
</style>
