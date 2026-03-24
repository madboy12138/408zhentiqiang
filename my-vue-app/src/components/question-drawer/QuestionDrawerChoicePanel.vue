<script setup>
import AnswerFeedbackPanel from './AnswerFeedbackPanel.vue'
import QuestionOptionsPanel from './QuestionOptionsPanel.vue'

// 选择题抽屉只负责拼接“选项区 + 反馈区”，提交和切题状态由外层 store 统一控制。
defineProps({
  options: {
    type: Array,
    default: () => []
  },
  selectedOption: {
    type: String,
    default: ''
  },
  isSubmitted: {
    type: Boolean,
    default: false
  },
  correctAnswer: {
    type: String,
    default: ''
  },
  canSelect: {
    type: Boolean,
    default: true
  },
  renderMarkdown: {
    type: Function,
    required: true
  },
  isCorrect: {
    type: Boolean,
    default: false
  },
  masteredToastVisible: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['select'])
</script>

<template>
  <div class="drawer-choice-panel">
    <QuestionOptionsPanel
      :options="options"
      :selected-option="selectedOption"
      :is-submitted="isSubmitted"
      :correct-answer="correctAnswer"
      :can-select="canSelect"
      :render-markdown="renderMarkdown"
      @select="emit('select', $event)"
    />

    <AnswerFeedbackPanel
      :is-submitted="isSubmitted"
      :is-correct="isCorrect"
      :selected-option="selectedOption"
      :correct-answer="correctAnswer"
      :mastered-toast-visible="masteredToastVisible"
    />
  </div>
</template>
