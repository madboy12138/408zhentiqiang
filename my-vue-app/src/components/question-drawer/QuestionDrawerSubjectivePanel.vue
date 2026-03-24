<script setup>
const props = defineProps({
  subQuestions: {
    type: Array,
    default: () => []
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

function handleInput(event) {
  // 主观题输入保持受控模式，草稿真正存放在外层状态里，便于切题后恢复。
  emit('update-draft', String(event?.target?.value || ''))
}
</script>

<template>
  <div class="subjective-panel">
    <section v-if="subQuestions?.length" class="sub-qa-list">
      <article v-for="item in subQuestions" :key="item.id" class="sub-qa-item">
        <h4>小问 {{ item.id }}</h4>
        <p class="sub-stem">{{ item.stem }}</p>
      </article>
    </section>

    <section class="subjective-workspace">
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
          class="secondary"
          :disabled="submitDisabled"
          @click="emit('submit')"
        >
          再次提交作答
        </button>
      </div>
    </section>

    <section v-if="hasLatestAnswer" class="subjective-latest-card">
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

.sub-qa-list {
  margin-top: 0.55rem;
  display: grid;
  gap: 0.45rem;
}

.sub-qa-item {
  border: 1px solid #d9e2ef;
  border-radius: 8px;
  padding: 0.5rem 0.55rem;
  background: #fff;
}

.sub-qa-item h4 {
  margin: 0 0 0.3rem;
  font-size: 0.84rem;
  color: #0f172a;
}

.sub-stem {
  margin: 0.2rem 0 0;
  color: #334155;
  font-size: 0.82rem;
}

.essay-label {
  display: block;
  margin-bottom: 0.5rem;
  font-size: 0.88rem;
  color: #334155;
}

.essay-input {
  width: 100%;
  min-height: 180px;
  border: 1px solid #d1d5db;
  border-radius: 10px;
  padding: 0.7rem;
  resize: vertical;
  font-size: 0.9rem;
  line-height: 1.7;
  background: #ffffff;
}

.essay-input:disabled {
  background: #f8fafc;
  color: #94a3b8;
  cursor: not-allowed;
}

.subjective-workspace,
.subjective-latest-card {
  border: 1px solid #dbe3ee;
  border-radius: 14px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
  padding: 0.9rem;
}

.subjective-workspace {
  display: grid;
  gap: 0.75rem;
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
  color: #64748b;
  font-size: 0.82rem;
  line-height: 1.6;
}

.subjective-count {
  flex-shrink: 0;
  border: 1px solid #dbeafe;
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  padding: 0.28rem 0.62rem;
  font-size: 0.78rem;
  font-weight: 700;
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
  color: #0f172a;
  font-size: 0.92rem;
}

.subjective-answer-text {
  margin: 0.75rem 0 0;
  white-space: pre-wrap;
  word-break: break-word;
  color: #334155;
  font-size: 0.88rem;
  line-height: 1.75;
}

.secondary {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: #fff;
  color: #0f172a;
  padding: 0.4rem 0.75rem;
  font-size: 0.86rem;
  cursor: pointer;
}

.secondary:disabled {
  opacity: 0.55;
  cursor: not-allowed;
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
