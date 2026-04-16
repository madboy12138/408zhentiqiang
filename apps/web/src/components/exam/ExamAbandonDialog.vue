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
  abandoning: {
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

const dialogCopy = computed(() => {
  if (props.saveProgress?.active) {
    return `正在保存最后修改：${Number(props.saveProgress?.completed || 0)} / ${Number(props.saveProgress?.total || 0)} 题。`
  }
  if (unsyncedCount.value > 0) {
    return `还有 ${unsyncedCount.value} 题未保存，请先重试。`
  }
  return '放弃后会保留本场记录为“已放弃”，不计入统计，也不能继续作答。'
})
</script>

<template>
  <Teleport to="body">
    <Transition name="overlay-fade">
      <div v-if="isOpen" class="exam-abandon-mask" @click="emit('close')"></div>
    </Transition>
    <Transition name="dialog-pop">
      <section
        v-if="isOpen"
        class="exam-abandon-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="确认放弃考试？"
        :style="accentStyle"
      >
        <header class="abandon-dialog-head">
          <h3>确认放弃考试？</h3>
          <button type="button" class="dialog-close" aria-label="关闭弹窗" :disabled="abandoning" @click="emit('close')">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M4 4l8 8M12 4 4 12" />
            </svg>
          </button>
        </header>

        <div class="abandon-dialog-body">
          <p class="abandon-dialog-copy">{{ dialogCopy }}</p>

          <dl class="abandon-dialog-stats">
            <div class="stats-item">
              <dt>已作答</dt>
              <dd>{{ answeredCount }}/{{ totalCount }}</dd>
            </div>
            <div class="stats-item">
              <dt>未作答</dt>
              <dd :class="{ warning: pendingReviewCount > 0 }">{{ pendingReviewCount }}</dd>
            </div>
          </dl>

          <div v-if="saveProgress?.active || unsyncedCount > 0" class="abandon-save-progress" :class="{ error: unsyncedCount > 0 }">
            <strong v-if="saveProgress?.active">保存进度 {{ saveProgress.completed || 0 }}/{{ saveProgress.total || 0 }}</strong>
            <strong v-else>保存未完成</strong>
            <p v-if="unsyncedCount > 0">未同步 {{ unsyncedCount }} 道题，重试成功后再放弃。</p>
            <button
              v-if="unsyncedCount > 0"
              type="button"
              class="secondary-btn"
              :disabled="abandoning"
              @click="emit('retry-failed-saves')"
            >
              重试保存
            </button>
          </div>
        </div>

        <footer class="abandon-dialog-actions">
          <button type="button" class="secondary-btn" :disabled="abandoning" @click="emit('close')">
            继续作答
          </button>
          <button type="button" class="danger-btn" :disabled="abandoning || unsyncedCount > 0" @click="emit('confirm')">
            {{ abandoning ? '放弃中...' : '确认放弃' }}
          </button>
        </footer>
      </section>
    </Transition>
  </Teleport>
</template>

<style scoped>
.exam-abandon-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.62);
  z-index: 59;
}

.exam-abandon-dialog {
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

.abandon-dialog-head,
.abandon-dialog-actions {
  padding-left: 1.25rem;
  padding-right: 1.25rem;
}

.abandon-dialog-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  padding-top: 1.1rem;
  padding-bottom: 0.7rem;
  border-bottom: 1px solid #e2e8f0;
}

.abandon-dialog-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.18rem;
  font-weight: 700;
  line-height: 1.3;
}

.dialog-close,
.secondary-btn,
.danger-btn {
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
.danger-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.abandon-dialog-body {
  padding: 1rem 1.25rem 0.45rem;
}

.abandon-dialog-copy {
  margin: 0;
  color: #64748b;
  font-size: 0.88rem;
  line-height: 1.7;
}

.abandon-dialog-stats {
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

.stats-item {
  display: grid;
  gap: 0.18rem;
}

.stats-item dt {
  color: #64748b;
  font-size: 0.76rem;
  font-weight: 600;
}

.stats-item dd {
  margin: 0;
  color: #0f172a;
  font-size: 1.15rem;
  font-weight: 700;
  line-height: 1.2;
}

.stats-item dd.warning {
  color: #c2410c;
}

.abandon-save-progress {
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

.abandon-save-progress.error {
  border-color: #fecaca;
  background: #fff1f2;
  color: #be123c;
}

.abandon-save-progress p {
  margin: 0;
  line-height: 1.6;
}

.abandon-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
  padding-top: 0.85rem;
  padding-bottom: 1.2rem;
}

.secondary-btn,
.danger-btn {
  min-width: 110px;
  height: 2.55rem;
  padding: 0 1rem;
  border-radius: 8px;
}

.secondary-btn {
  border: 1px solid #dbe5ef;
  background: #ffffff;
  color: #334155;
}

.danger-btn {
  border: none;
  background: #e11d48;
  color: #ffffff;
}
</style>
