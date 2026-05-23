<script setup>
/**
 * QuestionDrawerHeader
 * 抽屉顶部栏，负责题号、错题星标、结果态展示与关闭动作。
 */
import { computed, ref, watch } from 'vue'
import { getQuestionStatusLabel, getQuestionStatusToneClass } from '../../utils/questionStatus'
const props = defineProps({
  question: {
    type: Object,
    default: null
  },
  selectedTag: {
    type: String,
    default: 'unanswered'
  },
  isWrongCollected: {
    type: Boolean,
    default: false
  },
  wrongBookSaving: {
    type: Boolean,
    default: false
  },
  wrongBookError: {
    type: String,
    default: ''
  },
  starPop: {
    type: Boolean,
    default: false
  },
  isLoggedIn: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close', 'toggle-wrong', 'require-login'])

function handleToggleWrong() {
  // 错题本入口放在头部，但登录校验仍在组件边界完成，避免外层每次都重复判断。
  if (!props.isLoggedIn) {
    emit('require-login')
    return
  }
  emit('toggle-wrong')
}

const statusLabel = computed(() => getQuestionStatusLabel(props.selectedTag))
const statusToneClass = computed(() => getQuestionStatusToneClass(props.selectedTag, 'status'))
const wrongToggleLabel = computed(() => {
  if (props.wrongBookSaving) return '同步中...'
  return props.isWrongCollected ? '移出错题中心' : '加入错题中心'
})
const wrongToggleTitle = computed(() => {
  if (!props.isLoggedIn) return '登录后可管理错题中心'
  if (props.wrongBookError) return props.wrongBookError
  return wrongToggleLabel.value
})

const feedbackText = ref('')
let feedbackTimer = 0
function flashFeedback(text) {
  feedbackText.value = text
  if (feedbackTimer) window.clearTimeout(feedbackTimer)
  feedbackTimer = window.setTimeout(() => {
    feedbackText.value = ''
    feedbackTimer = 0
  }, 1600)
}

// 错题状态翻转后给一个短暂提示，避免用户点完按钮没感知。
watch(
  () => props.isWrongCollected,
  (next, prev) => {
    if (prev === undefined || next === prev) return
    if (props.wrongBookSaving) return
    flashFeedback(next ? '已加入错题中心' : '已移出错题中心')
  }
)

watch(
  () => props.wrongBookError,
  (next) => {
    if (next) flashFeedback(next)
  }
)
</script>

<template>
  <header class="drawer-head">
    <div class="head-title">
      <h2>{{ question ? `第 ${question.id} 题` : '题目详情' }}</h2>
    </div>
    <div class="head-tools" v-if="question">
      <span class="status-badge" :class="statusToneClass">{{ statusLabel }}</span>
      <Transition name="wrong-feedback">
        <span v-if="feedbackText" class="wrong-feedback-pill" role="status" aria-live="polite">{{ feedbackText }}</span>
      </Transition>
      <button
        class="collect-star wrong-toggle-btn"
        :class="{ active: isWrongCollected, pop: starPop, locked: !isLoggedIn, error: Boolean(wrongBookError) }"
        :disabled="wrongBookSaving"
        :title="wrongToggleTitle"
        @click="handleToggleWrong"
      >
        {{ wrongToggleLabel }}
      </button>
      <button class="close-btn" @click="emit('close')">关闭</button>
    </div>
    <button v-else class="close-btn" @click="emit('close')">关闭</button>
  </header>
</template>

<style scoped>
.drawer-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.9rem 1rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.78);
  gap: 0.6rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  backdrop-filter: blur(18px);
}

.drawer-head h2 {
  margin: 0;
  font-size: 1.08rem;
  color: var(--learn-text-strong);
}

.head-title {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.wrong-toggle-btn {
  min-width: 6.25rem;
  border: 1px solid var(--learn-line-muted);
  border-radius: 999px;
  background: var(--learn-ghost-soft);
  color: var(--learn-text-body);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
  padding: 0.34rem 0.78rem;
  font-size: 0.76rem;
  font-weight: 800;
  line-height: 1.1;
  box-shadow: var(--learn-panel-shadow-soft);
}

.wrong-toggle-btn:hover {
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.84) 0%, rgba(224, 231, 255, 0.74) 100%);
  color: var(--learn-primary-strong);
}

.wrong-toggle-btn.active {
  border-color: rgba(248, 113, 113, 0.34);
  background: linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(254, 226, 226, 0.9) 100%);
  color: var(--learn-danger-text);
}

.wrong-toggle-btn.error {
  border-color: #fecaca;
  background: #fff1f2;
  color: #be123c;
}

.wrong-toggle-btn.locked {
  opacity: 0.82;
}

.wrong-toggle-btn:disabled {
  opacity: 0.72;
  cursor: wait;
}

.wrong-toggle-btn.pop {
  animation: star-pop 0.24s ease-out;
}

@keyframes star-pop {
  0% {
    transform: scale(1);
  }
  45% {
    transform: scale(1.22);
  }
  100% {
    transform: scale(1);
  }
}

.close-btn {
  border: 1px solid var(--learn-line-muted);
  border-radius: 999px;
  padding: 0.34rem 0.72rem;
  background: var(--learn-ghost-soft);
  color: var(--learn-text-body);
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: var(--learn-panel-shadow-soft);
  font-weight: 700;
}

.close-btn:hover {
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.84) 0%, rgba(224, 231, 255, 0.74) 100%);
  color: var(--learn-text-strong);
}

.head-tools {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}

.wrong-feedback-pill {
  display: inline-flex;
  align-items: center;
  padding: 0.24rem 0.62rem;
  border-radius: 999px;
  background: linear-gradient(180deg, rgba(220, 252, 231, 0.96) 0%, rgba(187, 247, 208, 0.92) 100%);
  border: 1px solid rgba(34, 197, 94, 0.32);
  color: #15803d;
  font-size: 0.74rem;
  font-weight: 700;
  line-height: 1.1;
  box-shadow: 0 4px 12px rgba(34, 197, 94, 0.16);
}

.wrong-feedback-enter-active,
.wrong-feedback-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.wrong-feedback-enter-from {
  opacity: 0;
  transform: translateY(-4px);
}

.wrong-feedback-leave-to {
  opacity: 0;
  transform: translateY(2px);
}

.status-badge {
  border: 1px solid rgba(255, 255, 255, 0.74);
  border-radius: 999px;
  padding: 0.26rem 0.62rem;
  font-size: 0.74rem;
  font-weight: 800;
  line-height: 1.1;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
}

.status-badge.status-unanswered {
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.96) 0%, rgba(241, 245, 249, 0.9) 100%);
  color: var(--learn-text-body);
}

.status-badge.status-answered {
  background: var(--learn-primary-soft);
  color: var(--learn-primary-strong);
}

.status-badge.status-correct {
  background: linear-gradient(180deg, rgba(236, 253, 245, 0.96) 0%, rgba(220, 252, 231, 0.9) 100%);
  color: var(--learn-success-text);
}

.status-badge.status-wrong {
  background: linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(254, 226, 226, 0.9) 100%);
  color: var(--learn-danger-text);
}

@media (max-width: 560px) {
  .drawer-head {
    align-items: flex-start;
    flex-direction: column;
  }

  .head-title {
    width: 100%;
    justify-content: space-between;
  }

  .head-tools {
    width: 100%;
    justify-content: space-between;
  }

}
</style>
