<script setup>
const props = defineProps({
  isOpen: {
    type: Boolean,
    default: false
  },
  answeredCount: {
    type: Number,
    default: 0
  },
  totalCount: {
    type: Number,
    default: 0
  },
  markedCount: {
    type: Number,
    default: 0
  },
  submitting: {
    type: Boolean,
    default: false
  },
  timedOut: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close', 'confirm'])
</script>

<template>
  <Teleport to="body">
    <div v-if="isOpen" class="exam-submit-mask" @click="emit('close')"></div>
    <section
      v-if="isOpen"
      class="exam-submit-dialog"
      role="dialog"
      aria-modal="true"
      :aria-label="timedOut ? '超时交卷提醒' : '确认交卷'"
    >
      <header class="submit-dialog-head">
        <h3>{{ timedOut ? '考试已到时，准备交卷' : '确认现在交卷吗？' }}</h3>
        <button type="button" class="dialog-close" :disabled="submitting" @click="emit('close')">关闭</button>
      </header>

      <div class="submit-dialog-body">
        <p class="submit-dialog-copy">
          {{ timedOut ? '系统会先把还没落库的答案补保存，再提交本场考试。' : '交卷后客观题会立即判分，主观题会保留作答内容供你后续复盘。' }}
        </p>

        <dl class="submit-dialog-stats">
          <div>
            <dt>已作答</dt>
            <dd>{{ answeredCount }}/{{ totalCount }}</dd>
          </div>
          <div>
            <dt>待检查</dt>
            <dd>{{ Math.max(totalCount - answeredCount, 0) }}</dd>
          </div>
          <div>
            <dt>已标记</dt>
            <dd>{{ markedCount }}</dd>
          </div>
        </dl>
      </div>

      <footer class="submit-dialog-actions">
        <button type="button" class="secondary-btn" :disabled="submitting" @click="emit('close')">
          继续作答
        </button>
        <button type="button" class="primary-btn" :disabled="submitting" @click="emit('confirm')">
          {{ submitting ? '正在交卷...' : '确认交卷' }}
        </button>
      </footer>
    </section>
  </Teleport>
</template>

<style scoped>
.exam-submit-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.36);
  z-index: 49;
}

.exam-submit-dialog {
  position: fixed;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: min(92vw, 420px);
  border: 1px solid #dbe3ee;
  border-radius: 22px;
  background: #ffffff;
  box-shadow: 0 24px 44px rgba(15, 23, 42, 0.2);
  z-index: 50;
  overflow: hidden;
}

.submit-dialog-head,
.submit-dialog-actions {
  padding: 1rem 1.1rem;
}

.submit-dialog-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  border-bottom: 1px solid #edf2f7;
}

.submit-dialog-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1rem;
}

.dialog-close,
.secondary-btn,
.primary-btn {
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
}

.dialog-close {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #475569;
  padding: 0.38rem 0.76rem;
}

.submit-dialog-body {
  padding: 1rem 1.1rem 0.2rem;
}

.submit-dialog-copy {
  margin: 0;
  color: #475569;
  font-size: 0.88rem;
  line-height: 1.65;
}

.submit-dialog-stats {
  margin: 1rem 0 0;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.7rem;
}

.submit-dialog-stats div {
  border: 1px solid #dbe3ee;
  border-radius: 14px;
  background: #f8fafc;
  padding: 0.7rem 0.75rem;
}

.submit-dialog-stats dt {
  color: #64748b;
  font-size: 0.74rem;
}

.submit-dialog-stats dd {
  margin: 0.3rem 0 0;
  color: #0f172a;
  font-size: 1.02rem;
  font-weight: 800;
}

.submit-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.55rem;
}

.secondary-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #334155;
  padding: 0.5rem 0.92rem;
}

.primary-btn {
  border: 1px solid #2563eb;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  padding: 0.5rem 0.92rem;
  box-shadow: 0 10px 18px rgba(37, 99, 235, 0.18);
}

@media (max-width: 520px) {
  .submit-dialog-stats {
    grid-template-columns: 1fr;
  }

  .submit-dialog-actions {
    flex-direction: column-reverse;
  }
}
</style>
