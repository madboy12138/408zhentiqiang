/**
 * useStickySentinel
 * 监听哨兵元素交叉状态，用于控制统计栏吸顶样式。
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'

export function useStickySentinel() {
  const isStatsStuck = ref(false)
  const stickySentinel = ref(null)

  let observer

  onMounted(() => {
    observer = new IntersectionObserver(
      ([entry]) => {
        isStatsStuck.value = !entry.isIntersecting
      },
      { threshold: [1] }
    )

    if (stickySentinel.value) {
      observer.observe(stickySentinel.value)
    }
  })

  onBeforeUnmount(() => {
    if (observer) observer.disconnect()
  })

  return {
    isStatsStuck,
    stickySentinel
  }
}
