<script setup>
import { computed } from 'vue'
import { getVisibleSubQuestions } from '../../utils/subQuestionDisplay'

const props = defineProps({
  subQuestions: {
    type: Array,
    default: () => []
  },
  stemText: {
    type: String,
    default: ''
  },
  renderMarkdown: {
    type: Function,
    default: (value) => String(value || '')
  },
  isLoggedIn: {
    type: Boolean,
    default: false
  },
  draftText: {
    type: String,
    default: ''
  },
  draftHint: {
    type: String,
    default: ''
  },
  characterCount: {
    type: Number,
    default: 0
  },
  maxLength: {
    type: Number,
    default: 5000
  },
  submissionSummary: {
    type: String,
    default: ''
  },
  canResubmit: {
    type: Boolean,
    default: false
  },
  submitDisabled: {
    type: Boolean,
    default: true
  },
  hasLatestAnswer: {
    type: Boolean,
    default: false
  },
  latestAnswer: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update-draft', 'submit'])

const visibleSubQuestions = computed(() => getVisibleSubQuestions(props.subQuestions, props.stemText))

function handleInput(event) {
  // 主观题输入保持受控模式，草稿真正存放在外层状态里，便于切题后恢复。
  emit('update-draft', String(event?.target?.value || ''))
}
</script>

<template>
  <div class="subjective-panel">
    <section class="subjective-workspace learn-glass-card">
      <div v-if="visibleSubQuestions.length" class="subjective-prompts">
        <p class="subjective-prompts-title">作答要求</p>
        <ol class="subjective-prompts-list">
          <li
            v-for="(item, index) in visibleSubQuestions"
            :key="item.id"
            class="subjective-prompts-item"
          >
            <span v-if="visibleSubQuestions.length > 1" class="subjective-prompts-index">({{ index + 1 }})</span>
            <div class="subjective-prompts-text markdown-content" v-html="renderMarkdown(item.stem)"></div>
          </li>
        </ol>
      </div>

      <div class="subjective-head">
        <div>
          <span class="essay-label">我的作答</span>
          <p class="subjective-helper">{{ draftHint }}</p>
        </div>
        <span class="subjective-count">{{ characterCount }}/{{ maxLength }}</span>
      </div>

      <textarea
        class="essay-input"
        :value="draftText"
        :maxlength="maxLength"
        :disabled="!isLoggedIn"
        placeholder="写下你的推导过程、关键结论和作答思路。"
        @input="handleInput"
      ></textarea>

      <div class="subjective-actions">
        <span class="subjective-status">{{ submissionSummary }}</span>
        <button
          v-if="canResubmit"
          type="button"
          class="secondary learn-btn learn-btn-secondary"
          :disabled="submitDisabled"
          @click="emit('submit')"
        >
          再次提交作答
        </button>
      </div>
    </section>

    <section v-if="hasLatestAnswer" class="subjective-latest-card learn-glass-card">
      <div class="subjective-latest-head">
        <div>
          <h3>最近一次提交</h3>
          <p>{{ submissionSummary }}</p>
        </div>
      </div>
      <p class="subjective-answer-text">{{ latestAnswer }}</p>
    </section>
  </div>
</template>

<style scoped>
.subjective-panel {
  display: grid;
  gap: 0.75rem;
}

.essay-label {
  display: block;
  margin-bottom: 0.5rem;
  font-size: 0.88rem;
  color: var(--learn-text-body);
  font-weight: 800;
}

.essay-input {
  width: 100%;
  min-height: 180px;
  border: 1px solid rgba(226, 232, 240, 0.88);
  border-radius: 16px;
  padding: 0.82rem 0.9rem;
  resize: vertical;
  font-size: 0.92rem;
  line-height: 1.7;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.82);
}

.essay-input:disabled {
  background: #f8fafc;
  color: #94a3b8;
  cursor: not-allowed;
}

.subjective-workspace,
.subjective-latest-card {
  padding: 0.9rem;
}

.subjective-workspace {
  display: grid;
  gap: 0.75rem;
}

.subjective-prompts {
  display: grid;
  gap: 0.45rem;
}

.subjective-prompts-title {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 0.9rem;
  font-weight: 700;
}

.subjective-prompts-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 0.45rem;
}

.subjective-prompts-item {
  display: flex;
  align-items: flex-start;
  gap: 0.4rem;
  color: var(--learn-text-body);
  line-height: 1.7;
}

.subjective-prompts-index {
  flex-shrink: 0;
  color: var(--learn-text-muted);
  font-size: 0.84rem;
  line-height: 1.7;
}

.subjective-prompts-text :deep(p) {
  margin: 0;
}

.subjective-head,
.subjective-actions,
.subjective-latest-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.subjective-helper,
.subjective-latest-head p,
.subjective-status {
  margin: 0.2rem 0 0;
  color: var(--learn-text-muted);
  font-size: 0.82rem;
  line-height: 1.6;
}

.subjective-count {
  flex-shrink: 0;
  border: 1px solid rgba(255, 255, 255, 0.74);
  border-radius: 999px;
  background: var(--learn-primary-soft);
  color: var(--learn-primary-strong);
  padding: 0.28rem 0.62rem;
  font-size: 0.78rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
}

.subjective-actions {
  align-items: center;
}

.subjective-status {
  margin: 0;
}

.subjective-latest-card {
  margin-top: 0.2rem;
}

.subjective-latest-head h3 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 0.92rem;
}

.subjective-answer-text {
  margin: 0.75rem 0 0;
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--learn-text-body);
  font-size: 0.88rem;
  line-height: 1.75;
}

.secondary {
  padding: 0.4rem 0.75rem;
  font-size: 0.82rem;
}

@media (max-width: 640px) {
  .subjective-head,
  .subjective-actions,
  .subjective-latest-head {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
