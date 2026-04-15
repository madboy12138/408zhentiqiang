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
  }
})

const emit = defineEmits(['close', 'confirm', 'retry-failed-saves'])

const pendingReviewCount = computed(() => Math.max(props.totalCount - props.answeredCount, 0))
const unsyncedCount = computed(() => {
  return (Array.isArray(props.saveProgress?.failedUids) ? props.saveProgress.failedUids.length : 0) +
    (Array.isArray(props.saveProgress?.timedOutUids) ? props.saveProgress.timedOutUids.length : 0)
})

const dialogTitle = computed(() => (props.timedOut ? '考试已到时，准备交卷' : '确认现在交卷吗？'))

const dialogCopy = computed(() => {
  if (props.saveProgress?.active) {
    return `正在保存交卷前的最后修改：${Number(props.saveProgress?.completed || 0)} / ${Number(props.saveProgress?.total || 0)} 道题。`
  }
  if (unsyncedCount.value > 0) return `还有 ${unsyncedCount.value} 道题未同步，请先重试保存。`
  return props.timedOut
    ? '系统会先把还没落库的答案补保存，再提交本场考试。'
    : '交卷后客观题会立即判分，主观题会保留作答内容供你后续复盘。'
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
        :aria-label="timedOut ? '超时交卷提醒' : '确认交卷'"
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
              <dt>待检查</dt>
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
            继续作答
          </button>
          <button type="button" class="primary-btn" :disabled="submitting || unsyncedCount > 0" @click="emit('confirm')">
            {{ submitting ? '正在交卷...' : '确认交卷' }}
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
  background: rgba(2, 6, 23, 0.4);
  backdrop-filter: blur(8px);
  z-index: 49;
}

.exam-submit-dialog {
  position: fixed;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: min(92vw, 440px);
  border: 1px solid color-mix(in srgb, var(--card-accent) 14%, #e2e8f0 86%);
  border-radius: 24px;
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%) 0%, transparent 30%),
    rgba(255, 255, 255, 0.96);
  box-shadow: 0 30px 80px rgba(15, 23, 42, 0.26);
  z-index: 50;
  overflow: hidden;
}

.submit-dialog-head,
.submit-dialog-actions {
  padding-left: 1.2rem;
  padding-right: 1.2rem;
}

.submit-dialog-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  padding-top: 1rem;
  padding-bottom: 0.45rem;
}

.submit-dialog-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.24rem;
  font-weight: 600;
  line-height: 1.3;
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
  width: 2rem;
  height: 2rem;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: #94a3b8;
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
  background: rgba(148, 163, 184, 0.12);
  color: #475569;
}

.dialog-close:disabled,
.secondary-btn:disabled,
.primary-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.submit-dialog-body {
  padding: 0.15rem 1.2rem 0.35rem;
}

.submit-dialog-copy {
  margin: 0;
  color: rgba(71, 85, 105, 0.82);
  font-size: 0.86rem;
  line-height: 1.65;
}

.submit-dialog-stats {
  margin: 0.95rem 0 0;
  padding: 0.95rem 1rem;
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: 0.8rem;
  border-radius: 18px;
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.92) 0%, color-mix(in srgb, var(--card-accent) 5%, #ffffff 95%) 100%);
}

.submit-save-progress {
  margin-top: 0.82rem;
  border: 1px solid #dbe3ee;
  border-radius: 8px;
  background: #f8fafc;
  color: #475569;
  padding: 0.7rem 0.8rem;
  display: grid;
  gap: 0.35rem;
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
}

.secondary-btn {
  border: 1px solid color-mix(in srgb, var(--card-accent) 10%, #dbe3ee 90%);
  background: transparent;
  color: #334155;
  padding: 0.56rem 0.98rem;
}

.secondary-btn:hover:not(:disabled) {
  background: #f8fafc;
}

.primary-btn {
  border: 1px solid color-mix(in srgb, var(--card-accent) 42%, transparent 58%);
  background: linear-gradient(180deg, var(--card-accent) 0%, var(--card-illustration-end) 100%);
  color: #ffffff;
  padding: 0.56rem 0.98rem;
  box-shadow: 0 10px 18px color-mix(in srgb, var(--card-accent) 18%, rgba(15, 23, 42, 0.04));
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
