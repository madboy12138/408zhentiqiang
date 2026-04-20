<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  active: {
    type: Boolean,
    default: false
  },
  rect: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['select-color', 'save-comment', 'dismiss'])

const colors = ['yellow', 'red', 'green', 'blue']
const commentOpen = ref(false)
const commentText = ref('')
const selectedColor = ref('yellow')

watch(
  () => props.active,
  (value) => {
    if (!value) {
      commentOpen.value = false
      commentText.value = ''
      selectedColor.value = 'yellow'
    }
  }
)

const position = computed(() => {
  if (!props.rect) return { top: 0, left: 0, visibility: 'hidden' }
  const top = props.rect.top + window.scrollY - 46
  const left = props.rect.left + window.scrollX + props.rect.width / 2
  return {
    top: `${Math.max(top, 12)}px`,
    left: `${Math.max(left, 12)}px`,
    visibility: 'visible'
  }
})

function pickColor(color) {
  selectedColor.value = color
  emit('select-color', color)
}

function openComment() {
  commentOpen.value = true
}

function submitComment() {
  emit('save-comment', { color: selectedColor.value, comment: commentText.value.trim() })
  commentOpen.value = false
  commentText.value = ''
}

function cancel() {
  commentOpen.value = false
  commentText.value = ''
  emit('dismiss')
}
</script>

<template>
  <div v-if="active" class="highlight-toolbar" :style="position" @mousedown.stop @pointerdown.stop>
    <div class="color-row">
      <button
        v-for="color in colors"
        :key="color"
        type="button"
        class="color-swatch"
        :class="`is-${color}`"
        :aria-label="`用 ${color} 高亮`"
        @click="pickColor(color)"
      ></button>
      <button type="button" class="comment-btn" @click="openComment">+ 旁批</button>
      <button type="button" class="dismiss-btn" @click="cancel">关闭</button>
    </div>
    <div v-if="commentOpen" class="comment-row">
      <textarea
        v-model="commentText"
        rows="3"
        placeholder="添加旁批（可选）"
        class="comment-input"
        @keydown.enter.prevent.exact="submitComment"
      ></textarea>
      <button type="button" class="save-btn" @click="submitComment">保存</button>
    </div>
  </div>
</template>

<style scoped>
.highlight-toolbar {
  position: absolute;
  z-index: 40;
  transform: translateX(-50%);
  background: rgba(255, 255, 255, 0.98);
  border-radius: 14px;
  padding: 0.45rem 0.55rem;
  box-shadow: 0 16px 32px -12px rgba(15, 23, 42, 0.45);
  border: 1px solid rgba(148, 163, 184, 0.3);
  display: grid;
  gap: 0.4rem;
  min-width: 14rem;
}

.color-row {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}

.color-swatch {
  width: 1.3rem;
  height: 1.3rem;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.45);
  cursor: pointer;
  transition: transform 0.1s ease;
}

.color-swatch:hover {
  transform: scale(1.1);
}

.color-swatch.is-yellow {
  background: rgba(250, 204, 21, 0.6);
}
.color-swatch.is-red {
  background: rgba(248, 113, 113, 0.6);
}
.color-swatch.is-green {
  background: rgba(74, 222, 128, 0.6);
}
.color-swatch.is-blue {
  background: rgba(96, 165, 250, 0.6);
}

.comment-btn,
.dismiss-btn {
  margin-left: auto;
  padding: 0.26rem 0.55rem;
  border-radius: 999px;
  border: 0;
  background: rgba(37, 99, 235, 0.12);
  color: #1d4ed8;
  font-size: 0.75rem;
  font-weight: 600;
  cursor: pointer;
}

.dismiss-btn {
  background: rgba(148, 163, 184, 0.22);
  color: #475569;
  margin-left: 0.25rem;
}

.comment-btn:hover {
  background: rgba(37, 99, 235, 0.2);
}

.comment-row {
  display: grid;
  gap: 0.4rem;
}

.comment-input {
  width: 100%;
  min-height: 3.2rem;
  padding: 0.5rem 0.65rem;
  border: 1px solid rgba(148, 163, 184, 0.45);
  border-radius: 10px;
  font-size: 0.82rem;
  color: #0f172a;
  resize: vertical;
}

.save-btn {
  justify-self: end;
  padding: 0.32rem 0.85rem;
  border-radius: 999px;
  border: 0;
  background: #2563eb;
  color: #ffffff;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}

.save-btn:hover {
  background: #1d4ed8;
}
</style>
