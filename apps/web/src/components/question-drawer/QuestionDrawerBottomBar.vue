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
    <button class="nav-btn" :disabled="!hasPrev" @click="emit('prev')">上一题</button>
    <span class="progress-text">{{ progressText }}</span>
    <div class="right-actions">
      <button v-if="!isSubmitted" class="primary" :disabled="isSubmitDisabled" @click="emit('submit')">{{ submitText }}</button>
      <button v-else ref="nextActionBtnRef" class="nav-btn" @click="emit('next')">{{ nextActionText }}</button>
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
  border-top: 1px solid #f1f5f9;
  backdrop-filter: blur(4px);
  box-shadow: 0 -10px 24px rgba(15, 23, 42, 0.08);
}

.progress-text {
  color: #475569;
  font-size: 0.86rem;
  font-weight: 600;
}

.nav-btn {
  border: 1px solid #e5e7eb;
  background: #f8fafc;
  color: #475569;
  border-radius: 999px;
  padding: 0.45rem 0.88rem;
  font-size: 0.84rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.nav-btn:hover:not(:disabled) {
  border-color: #dbeafe;
  background: #eff6ff;
  color: #1d4ed8;
}

.nav-btn:disabled {
  color: #94a3b8;
  border-color: #e2e8f0;
  background: #f8fafc;
  cursor: not-allowed;
}

.right-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
}

.primary {
  border-radius: 999px;
  padding: 0.5rem 0.96rem;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  border: none;
  background: #3b82f6;
  color: #fff;
  box-shadow: 0 10px 20px rgba(59, 130, 246, 0.2);
  transition: background-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.primary:hover:not(:disabled) {
  background: #2563eb;
  box-shadow: 0 12px 22px rgba(37, 99, 235, 0.24);
  transform: translateY(-1px);
}

.primary:disabled {
  background: #bfdbfe;
  color: #eff6ff;
  box-shadow: none;
  cursor: not-allowed;
}
</style>
