<script setup>
/**
 * AnswerFeedbackPanel
 * 抽屉答案反馈区，负责正误反馈与轻量提示。
 */
const props = defineProps({
  isSubmitted: {
    type: Boolean,
    default: false
  },
  isCorrect: {
    type: Boolean,
    default: false
  },
  selectedOption: {
    type: String,
    default: ''
  },
  correctAnswer: {
    type: String,
    default: ''
  },
  correctToastVisible: {
    type: Boolean,
    default: false
  }
})
</script>

<template>
  <div
    v-if="isSubmitted"
    class="feedback"
    :class="isCorrect ? 'feedback-correct' : 'feedback-wrong'"
  >
    <div v-if="correctToastVisible" class="correct-toast" role="status" aria-live="polite">
      这道题本次回答正确，可以继续下一题。
    </div>
    <p class="feedback-title" :class="isCorrect ? 'text-correct' : 'text-wrong'">
      {{ isCorrect ? '✅ 回答正确' : '❌ 回答错误' }}
    </p>
    <div class="feedback-info-row">
      <p class="feedback-info-item"><span>你的答案：</span><strong>{{ selectedOption || '未选择' }}</strong></p>
      <p class="feedback-info-item"><span>参考答案：</span><strong>{{ correctAnswer || '暂无' }}</strong></p>
    </div>
  </div>
</template>

<style scoped>
.feedback {
  margin-top: 0.9rem;
  border-radius: 18px;
  padding: 0.82rem 0.86rem;
  background: var(--learn-panel-bg-solid);
  border: 1px solid rgba(255, 255, 255, 0.78);
  box-shadow: var(--learn-panel-shadow-soft);
}

.feedback p {
  margin: 0.25rem 0;
  color: var(--learn-text-body);
  font-size: 0.88rem;
}

.feedback-correct {
  background: linear-gradient(180deg, rgba(240, 253, 244, 0.98) 0%, rgba(220, 252, 231, 0.92) 100%);
  border-color: rgba(134, 239, 172, 0.88);
}

.feedback-wrong {
  background: linear-gradient(180deg, rgba(254, 242, 242, 0.98) 0%, rgba(255, 241, 242, 0.92) 100%);
  border-color: rgba(252, 165, 165, 0.88);
}

.feedback-title {
  margin: 0;
  font-size: 0.9rem;
  font-weight: 600;
}

.text-correct {
  color: #67c23a;
}

.text-wrong {
  color: #f56c6c;
}

.feedback-info-row {
  margin-top: 0.4rem;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.65rem;
}

.feedback-info-item {
  margin: 0;
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  color: #334155;
  font-size: 0.87rem;
}

.feedback-info-item span {
  color: var(--learn-text-muted);
}

.feedback-info-item strong {
  font-size: 0.9rem;
  font-weight: 700;
  color: var(--learn-text-strong);
}

.correct-toast {
  margin-bottom: 0.45rem;
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  border: 1px solid #bbf7d0;
  background: #ecfdf3;
  color: #15803d;
  border-radius: 999px;
  padding: 0.18rem 0.56rem;
  font-size: 0.78rem;
  font-weight: 600;
}

</style>
