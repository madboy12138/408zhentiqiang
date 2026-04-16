<script setup>
import { computed } from 'vue'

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
  },
  saveProgress: {
    type: Object,
    default: () => ({})
  },
  accentStyle: {
    type: Object,
    default: () => ({})
  }
})

const emit = defineEmits(['close', 'confirm', 'retry-failed-saves'])

const pendingReviewCount = computed(() => Math.max(props.totalCount - props.answeredCount, 0))
const unsyncedCount = computed(() => {
  return (Array.isArray(props.saveProgress?.failedUids) ? props.saveProgress.failedUids.length : 0) +
    (Array.isArray(props.saveProgress?.timedOutUids) ? props.saveProgress.timedOutUids.length : 0)
})

const dialogTitle = computed(() => (props.timedOut ? '考试已结束' : '确认交卷？'))

const dialogCopy = computed(() => {
  if (props.saveProgress?.active) {
    return `正在保存最后修改：${Number(props.saveProgress?.completed || 0)} / ${Number(props.saveProgress?.total || 0)} 题。`
  }
  if (unsyncedCount.value > 0) return `还有 ${unsyncedCount.value} 题未保存，请先重试。`
  return props.timedOut
    ? '考试已到时，请先完成保存再交卷。'
    : '交卷后进入评分流程，主观题答案保留用于复盘。'
})
</script>

<template>
  <Teleport to="body">
    <Transition name="overlay-fade">
      <div v-if="isOpen" class="exam-submit-mask" @click="emit('close')"></div>
    </Transition>
    <Transition name="dialog-pop">
      <section
        v-if="isOpen"
        class="exam-submit-dialog"
        role="dialog"
        aria-modal="true"
        :aria-label="dialogTitle"
        :style="accentStyle"
      >
        <header class="submit-dialog-head">
          <h3>{{ dialogTitle }}</h3>
          <button type="button" class="dialog-close" aria-label="关闭弹窗" :disabled="submitting" @click="emit('close')">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M4 4l8 8M12 4 4 12" />
            </svg>
          </button>
        </header>

        <div class="submit-dialog-body">
          <p class="submit-dialog-copy">{{ dialogCopy }}</p>

          <dl class="submit-dialog-stats">
            <div class="stats-item">
              <dt>已作答</dt>
              <dd>{{ answeredCount }}/{{ totalCount }}</dd>
            </div>
            <div class="stats-item">
              <dt>未作答</dt>
              <dd :class="{ warning: pendingReviewCount > 0 }">{{ pendingReviewCount }}</dd>
            </div>
            <div class="stats-item">
              <dt>已标记</dt>
              <dd>{{ markedCount }}</dd>
            </div>
          </dl>

          <div v-if="saveProgress?.active || unsyncedCount > 0" class="submit-save-progress" :class="{ error: unsyncedCount > 0 }">
            <strong v-if="saveProgress?.active">保存进度 {{ saveProgress.completed || 0 }}/{{ saveProgress.total || 0 }}</strong>
            <strong v-else>保存未完成</strong>
            <p v-if="unsyncedCount > 0">未同步 {{ unsyncedCount }} 道题，重试成功后再交卷。</p>
            <button
              v-if="unsyncedCount > 0"
              type="button"
              class="secondary-btn"
              :disabled="submitting"
              @click="emit('retry-failed-saves')"
            >
              重试保存
            </button>
          </div>
        </div>

        <footer class="submit-dialog-actions">
          <button type="button" class="secondary-btn" :disabled="submitting" @click="emit('close')">
            返回检查
          </button>
          <button type="button" class="primary-btn" :disabled="submitting || unsyncedCount > 0" @click="emit('confirm')">
            {{ submitting ? '交卷中...' : '交卷' }}
          </button>
        </footer>
      </section>
    </Transition>
  </Teleport>
</template>

<style scoped>
.exam-submit-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.62);
  z-index: 59;
}

.exam-submit-dialog {
  position: fixed;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: min(92vw, 456px);
  border: 1px solid #dbe5ef;
  border-radius: 12px;
  background: #ffffff;
  box-shadow: 0 24px 52px rgba(15, 23, 42, 0.18);
  z-index: 60;
  overflow: hidden;
}

.submit-dialog-head,
.submit-dialog-actions {
  padding-left: 1.25rem;
  padding-right: 1.25rem;
}

.submit-dialog-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  padding-top: 1.1rem;
  padding-bottom: 0.7rem;
  border-bottom: 1px solid #e2e8f0;
}

.submit-dialog-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.18rem;
  font-weight: 700;
  line-height: 1.3;
}

.dialog-close,
.secondary-btn,
.primary-btn {
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.18s ease, border-color 0.18s ease, color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease;
}

.dialog-close {
  width: 2rem;
  height: 2rem;
  border: 1px solid #dbe5ef;
  border-radius: 8px;
  background: #ffffff;
  color: #64748b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  flex: 0 0 auto;
}

.dialog-close svg {
  width: 0.9rem;
  height: 0.9rem;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
}

.dialog-close:hover:not(:disabled) {
  border-color: #cbd5e1;
  background: #f8fafc;
  color: #0f172a;
}

.dialog-close:disabled,
.secondary-btn:disabled,
.primary-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.submit-dialog-body {
  padding: 1rem 1.25rem 0.45rem;
}

.submit-dialog-copy {
  margin: 0;
  color: #64748b;
  font-size: 0.88rem;
  line-height: 1.7;
}

.submit-dialog-stats {
  margin: 1rem 0 0;
  padding: 0.95rem 1rem;
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: 0.8rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #f8fafc;
}

.submit-save-progress {
  margin-top: 0.9rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #f8fafc;
  color: #475569;
  padding: 0.78rem 0.84rem;
  display: grid;
  gap: 0.42rem;
  font-size: 0.82rem;
}

.submit-save-progress.error {
  border-color: #fecaca;
  background: #fff1f2;
  color: #be123c;
}

.submit-save-progress p {
  margin: 0;
}

.stats-item {
  min-width: 0;
  flex: 1 1 0;
  display: grid;
  gap: 0.32rem;
}

.submit-dialog-stats dt {
  color: #64748b;
  font-size: 0.74rem;
  font-weight: 700;
}

.submit-dialog-stats dd {
  margin: 0;
  color: #0f172a;
  font-size: 1.55rem;
  font-weight: 800;
  line-height: 1.1;
  letter-spacing: -0.03em;
}

.submit-dialog-stats dd.warning {
  color: #c2410c;
}

.submit-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.55rem;
  padding-top: 1rem;
  padding-bottom: 1.15rem;
  border-top: 1px solid #e2e8f0;
}

.secondary-btn {
  border: 1px solid #d0d5dd;
  border-radius: 8px;
  background: #ffffff;
  color: #344054;
  padding: 0.6rem 1rem;
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
}

.secondary-btn:hover:not(:disabled) {
  background: #f8fafc;
  border-color: #cbd5e1;
  color: #0f172a;
  transform: translateY(-1px);
}

.primary-btn {
  border: 1px solid transparent;
  border-radius: 8px;
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
  color: #ffffff;
  padding: 0.6rem 1rem;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.2),
    0 12px 24px color-mix(in srgb, var(--card-accent) 20%, rgba(15, 23, 42, 0.04));
}

.primary-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.24),
    0 14px 28px color-mix(in srgb, var(--card-accent) 22%, rgba(15, 23, 42, 0.05));
}

@media (max-width: 520px) {
  .submit-dialog-stats {
    flex-direction: column;
  }

  .submit-dialog-actions {
    flex-direction: column-reverse;
  }
}
</style>
