<script setup>
/**
 * AnimatedNumber
 * 数字渐变显示组件，用于统计数值的平滑过渡。
 */
import { onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps({
  value: {
    type: Number,
    required: true
  },
  duration: {
    type: Number,
    default: 360
  }
})

const displayValue = ref(props.value)
let rafId = 0

function easeOutCubic(t) {
  return 1 - Math.pow(1 - t, 3)
}

function animateTo(nextValue) {
  cancelAnimationFrame(rafId)

  const from = displayValue.value
  const delta = nextValue - from
  if (delta === 0) return

  const start = performance.now()

  const step = (time) => {
    const elapsed = time - start
    const progress = Math.min(elapsed / props.duration, 1)
    const eased = easeOutCubic(progress)
    displayValue.value = Math.round(from + delta * eased)

    if (progress < 1) {
      rafId = requestAnimationFrame(step)
    }
  }

  rafId = requestAnimationFrame(step)
}

watch(
  () => props.value,
  (next) => animateTo(next)
)

onBeforeUnmount(() => {
  cancelAnimationFrame(rafId)
})
</script>

<template>
  <span>{{ displayValue }}</span>
</template>
