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
    // 提交成功后把焦点切到“下一题”，便于键盘用户连续刷题。
    requestAnimationFrame(() => {
      nextActionBtnRef.value?.focus()
    })
  }
)
</script>

<template>
  <div class="bottom-action-bar">
    <button class="nav-btn learn-btn learn-btn-secondary" :disabled="!hasPrev" @click="emit('prev')">上一题</button>
    <span class="progress-text">{{ progressText }}</span>
    <div class="right-actions">
      <button v-if="!isSubmitted" class="primary learn-btn learn-btn-primary" :disabled="isSubmitDisabled" @click="emit('submit')">{{ submitText }}</button>
      <button v-else ref="nextActionBtnRef" class="nav-btn learn-btn learn-btn-secondary" @click="emit('next')">{{ nextActionText }}</button>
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
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.97) 0%, rgba(248, 250, 252, 0.95) 100%);
  border-top: 1px solid rgba(255, 255, 255, 0.78);
  backdrop-filter: blur(16px);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 -10px 24px rgba(15, 23, 42, 0.08);
}

.progress-text {
  color: var(--learn-text-body);
  font-size: 0.86rem;
  font-weight: 800;
}

.nav-btn {
  padding: 0.45rem 0.88rem;
  font-size: 0.84rem;
}

.nav-btn:hover:not(:disabled) {
  color: var(--learn-primary-strong);
}

.nav-btn:disabled {
  color: var(--learn-text-soft);
}

.right-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
}

.primary {
  padding: 0.5rem 0.96rem;
  font-size: 0.84rem;
}

.primary:disabled {
  color: #eff6ff;
}
</style>
