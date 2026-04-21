<script setup>
import { computed } from 'vue'

/**
 * HourglassSvg
 * 倒计时沙漏核心视觉：上沙 = 剩余天数占比，下沙 = 已坚持天数占比，颈部每秒落沙动画。
 * 纯 SVG + CSS 变量驱动，不依赖响应式 ticker，保证动画帧率稳定。
 */
const props = defineProps({
  size: {
    type: String,
    default: 'md',
    validator: (value) => ['sm', 'md', 'lg'].includes(value)
  },
  topProgress: {
    type: Number,
    default: 1
  },
  bottomProgress: {
    type: Number,
    default: 0
  },
  phase: {
    type: String,
    default: 'baseline'
  }
})

const sizePresets = {
  sm: { width: 28, height: 36 },
  md: { width: 120, height: 160 },
  lg: { width: 180, height: 240 }
}

const dimensions = computed(() => sizePresets[props.size] || sizePresets.md)

const clampedTop = computed(() => Math.max(0, Math.min(props.topProgress ?? 0, 1)))
const clampedBottom = computed(() => Math.max(0, Math.min(props.bottomProgress ?? 0, 1)))

const phaseClass = computed(() => `phase-${props.phase || 'baseline'}`)

const cssVars = computed(() => ({
  '--top-progress': clampedTop.value,
  '--bottom-progress': clampedBottom.value,
  '--hourglass-width': `${dimensions.value.width}px`,
  '--hourglass-height': `${dimensions.value.height}px`
}))
</script>

<template>
  <div
    class="hourglass"
    :class="[`size-${size}`, phaseClass]"
    :style="cssVars"
    aria-hidden="true"
  >
    <svg
      class="hourglass-svg"
      :width="dimensions.width"
      :height="dimensions.height"
      viewBox="0 0 120 160"
      preserveAspectRatio="xMidYMid meet"
    >
      <!-- 外框：玻璃体轮廓 -->
      <defs>
        <clipPath id="hg-top-clip">
          <!-- 上半部三角倒扣：顶宽 96, 颈宽 8, 高 66 -->
          <polygon points="12,10 108,10 64,76 56,76" />
        </clipPath>
        <clipPath id="hg-bottom-clip">
          <!-- 下半部三角正放：颈宽 8, 底宽 96, 高 66 -->
          <polygon points="56,84 64,84 108,150 12,150" />
        </clipPath>
        <linearGradient id="hg-glass" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="rgba(255,255,255,0.55)" />
          <stop offset="100%" stop-color="rgba(255,255,255,0.12)" />
        </linearGradient>
      </defs>

      <!-- 玻璃体填充（上下两腔） -->
      <polygon points="12,10 108,10 64,76 56,76" fill="url(#hg-glass)" />
      <polygon points="56,84 64,84 108,150 12,150" fill="url(#hg-glass)" />

      <!-- 上沙堆（随 top-progress 从顶部堆积；越接近考试越少） -->
      <g clip-path="url(#hg-top-clip)">
        <rect
          class="sand sand-top"
          x="0"
          y="0"
          width="120"
          height="76"
        />
      </g>

      <!-- 下沙堆（随 bottom-progress 从底部堆积；已坚持越久堆越高） -->
      <g clip-path="url(#hg-bottom-clip)">
        <rect
          class="sand sand-bottom"
          x="0"
          y="0"
          width="120"
          height="66"
        />
      </g>

      <!-- 颈部持续落沙：仅在仍有剩余时出现 -->
      <g v-if="clampedTop > 0">
        <circle class="sand-grain grain-a" cx="60" cy="80" r="1.4" />
        <circle class="sand-grain grain-b" cx="60" cy="80" r="1.2" />
        <circle class="sand-grain grain-c" cx="60" cy="80" r="1.6" />
      </g>

      <!-- 玻璃外壳描边 -->
      <polygon
        class="hourglass-frame"
        points="12,10 108,10 64,76 108,150 12,150 56,76"
        fill="none"
      />
      <!-- 上下木帽 -->
      <rect class="hourglass-cap" x="6" y="6" width="108" height="6" rx="3" />
      <rect class="hourglass-cap" x="6" y="148" width="108" height="6" rx="3" />
    </svg>
  </div>
</template>

<style scoped>
.hourglass {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: var(--hourglass-width);
  height: var(--hourglass-height);
  /* 阶段色：默认蓝；其他阶段覆盖 */
  --sand-color-top: #60a5fa;
  --sand-color-bottom: #2563eb;
  --sand-grain-color: #1d4ed8;
  --frame-color: rgba(30, 58, 138, 0.42);
  --cap-color: #1e3a8a;
}

.hourglass.phase-strengthen {
  --sand-color-top: #38bdf8;
  --sand-color-bottom: #0ea5e9;
  --sand-grain-color: #0369a1;
  --frame-color: rgba(2, 132, 199, 0.4);
  --cap-color: #0369a1;
}

.hourglass.phase-sprint {
  --sand-color-top: #fb923c;
  --sand-color-bottom: #f97316;
  --sand-grain-color: #c2410c;
  --frame-color: rgba(194, 65, 12, 0.45);
  --cap-color: #9a3412;
}

.hourglass.phase-final {
  --sand-color-top: #f87171;
  --sand-color-bottom: #dc2626;
  --sand-grain-color: #991b1b;
  --frame-color: rgba(153, 27, 27, 0.55);
  --cap-color: #7f1d1d;
  animation: hg-pulse 1.8s ease-in-out infinite;
}

.hourglass.phase-today {
  --sand-color-top: #fbbf24;
  --sand-color-bottom: #f59e0b;
  --sand-grain-color: #b45309;
  --frame-color: rgba(180, 83, 9, 0.55);
  --cap-color: #78350f;
}

.hourglass.phase-passed {
  --sand-color-top: #cbd5e1;
  --sand-color-bottom: #94a3b8;
  --sand-grain-color: #64748b;
  --frame-color: rgba(100, 116, 139, 0.45);
  --cap-color: #475569;
}

.hourglass-svg {
  width: 100%;
  height: 100%;
  display: block;
  overflow: visible;
}

.hourglass-frame {
  stroke: var(--frame-color);
  stroke-width: 2;
  stroke-linejoin: round;
}

.hourglass-cap {
  fill: var(--cap-color);
}

.sand {
  fill: var(--sand-color-top);
  transition: transform 0.6s cubic-bezier(0.22, 1, 0.36, 1);
  transform-origin: bottom;
}

.sand-top {
  /* 上沙随 top-progress 占据顶部：从顶向下垂直压缩 */
  transform: scaleY(var(--top-progress, 1));
  transform-origin: top;
}

.sand-bottom {
  /* 下沙从底部堆积 */
  fill: var(--sand-color-bottom);
  transform: scaleY(var(--bottom-progress, 0));
  transform-origin: bottom;
}

.sand-grain {
  fill: var(--sand-grain-color);
  opacity: 0;
}

.grain-a {
  animation: hg-grain-fall 1.2s linear infinite;
}

.grain-b {
  animation: hg-grain-fall 1.2s linear infinite;
  animation-delay: 0.4s;
}

.grain-c {
  animation: hg-grain-fall 1.2s linear infinite;
  animation-delay: 0.8s;
}

@keyframes hg-grain-fall {
  0% {
    opacity: 0;
    transform: translate(0, -4px);
  }
  10% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: translate(0, 66px);
  }
}

@keyframes hg-pulse {
  0%, 100% {
    filter: drop-shadow(0 0 0 rgba(220, 38, 38, 0));
  }
  50% {
    filter: drop-shadow(0 0 6px rgba(220, 38, 38, 0.55));
  }
}

.size-sm {
  --hourglass-width: 24px;
  --hourglass-height: 30px;
}

@media (prefers-reduced-motion: reduce) {
  .sand-grain,
  .hourglass.phase-final {
    animation: none;
  }
}
</style>
