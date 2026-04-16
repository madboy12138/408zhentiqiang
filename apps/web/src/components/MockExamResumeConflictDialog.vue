<script setup>
import { computed } from 'vue'

const props = defineProps({
  isOpen: {
    type: Boolean,
    default: false
  },
  session: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['close', 'confirm'])

const usedMinutesText = computed(() => {
  const usedMinutes = Number(props.session?.usedMinutes || 0)
  return usedMinutes > 0 ? `${usedMinutes} 分钟` : '刚开始'
})
</script>

<template>
  <Teleport to="body">
    <Transition name="overlay-fade">
      <div v-if="isOpen" class="resume-conflict-mask" @click="emit('close')"></div>
    </Transition>
    <Transition name="dialog-pop">
      <section
        v-if="isOpen"
        class="resume-conflict-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="继续未完成考试"
      >
        <header class="resume-conflict-head">
          <h3>还有一场考试未完成</h3>
          <button type="button" class="dialog-close" aria-label="关闭弹窗" @click="emit('close')">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M4 4l8 8M12 4 4 12" />
            </svg>
          </button>
        </header>

        <div class="resume-conflict-body">
          <p>当前科目还有一场未完成的模考。开始新考试前，请先处理当前考试。</p>

          <dl class="resume-conflict-stats">
            <div class="stats-item">
              <dt>当前年份</dt>
              <dd>{{ session?.year || '--' }} 年</dd>
            </div>
            <div class="stats-item">
              <dt>已用时间</dt>
              <dd>{{ usedMinutesText }}</dd>
            </div>
          </dl>
        </div>

        <footer class="resume-conflict-actions">
          <button type="button" class="secondary-btn" @click="emit('close')">取消</button>
          <button type="button" class="primary-btn" @click="emit('confirm')">继续当前考试</button>
        </footer>
      </section>
    </Transition>
  </Teleport>
</template>

<style scoped>
.resume-conflict-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.62);
  z-index: 59;
}

.resume-conflict-dialog {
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

.resume-conflict-head,
.resume-conflict-actions {
  padding-left: 1.25rem;
  padding-right: 1.25rem;
}

.resume-conflict-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  padding-top: 1.1rem;
  padding-bottom: 0.7rem;
  border-bottom: 1px solid #e2e8f0;
}

.resume-conflict-head h3 {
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

.resume-conflict-body {
  padding: 1rem 1.25rem 0.45rem;
  display: grid;
  gap: 1rem;
}

.resume-conflict-body p {
  margin: 0;
  color: #64748b;
  font-size: 0.88rem;
  line-height: 1.7;
}

.resume-conflict-stats {
  margin: 0;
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

.resume-conflict-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
  padding-top: 0.85rem;
  padding-bottom: 1.2rem;
}

.secondary-btn,
.primary-btn {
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

.primary-btn {
  border: none;
  background: #4f80ff;
  color: #ffffff;
}
</style>
