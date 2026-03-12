<script setup>
/**
 * AnswerFeedbackPanel
 * 抽屉答案反馈区，负责正误反馈、掌握提示与错题移除操作。
 */
const props = defineProps({
  isSubmitted: {
    type: Boolean,
    default: false
  },
  showExplanation: {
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
  isPracticeMode: {
    type: Boolean,
    default: false
  },
  masteredToastVisible: {
    type: Boolean,
    default: false
  },
  isWrongCollected: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['remove-wrong'])

function removeFromMistakeBook() {
  if (!props.isWrongCollected) return
  emit('remove-wrong')
}
</script>

<template>
  <div
    v-if="isSubmitted"
    class="feedback"
    :class="isCorrect ? 'feedback-correct' : 'feedback-wrong'"
  >
    <div v-if="masteredToastVisible" class="mastered-toast" role="status" aria-live="polite">
      🎉 恭喜，该错题已掌握！
    </div>
    <p class="feedback-title" :class="isCorrect ? 'text-correct' : 'text-wrong'">
      {{ isCorrect ? '✅ 回答正确' : '❌ 回答错误' }}
    </p>
    <div class="feedback-info-row">
      <p class="feedback-info-item"><span>你的答案：</span><strong>{{ selectedOption || '未选择' }}</strong></p>
      <p class="feedback-info-item"><span>参考答案：</span><strong>{{ correctAnswer || '暂无' }}</strong></p>
    </div>
    <div v-if="isPracticeMode && isCorrect" class="mastered-action-row">
      <button class="mastered-btn" :disabled="!isWrongCollected" @click="removeFromMistakeBook">
        {{ isWrongCollected ? '移出错题本' : '已移出错题本' }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.feedback {
  margin-top: 0.9rem;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 0.7rem;
  background: #f8fafc;
}

.feedback p {
  margin: 0.25rem 0;
  color: #334155;
  font-size: 0.88rem;
}

.feedback-correct {
  background: #f0f9eb;
  border-color: #e1f3d8;
}

.feedback-wrong {
  background: #fef0f0;
  border-color: #fde2e2;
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

.feedback-info-item strong {
  font-size: 0.89rem;
  color: #0f172a;
}

.mastered-toast {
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

.mastered-action-row {
  margin-top: 0.52rem;
  display: flex;
  justify-content: flex-end;
}

.mastered-btn {
  border: 1px solid #86efac;
  background: #dcfce7;
  color: #166534;
  border-radius: 8px;
  padding: 0.28rem 0.58rem;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}

.mastered-btn:hover:not(:disabled) {
  border-color: #4ade80;
  background: #bbf7d0;
}

.mastered-btn:disabled {
  border-color: #d1d5db;
  background: #f8fafc;
  color: #94a3b8;
  cursor: not-allowed;
}
</style>
