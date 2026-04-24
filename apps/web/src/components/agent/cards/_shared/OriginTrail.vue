<script setup>
import { computed } from 'vue'

const props = defineProps({
  trail: {
    type: Object,
    default: () => ({})
  }
})

const refs = computed(() => Array.isArray(props.trail?.refs) ? props.trail.refs : [])
const label = computed(() => String(props.trail?.label || '').trim())
const hasOrigin = computed(() => Boolean(props.trail?.hasOrigin && (label.value || refs.value.length > 0)))
</script>

<template>
  <nav
    v-if="hasOrigin"
    class="origin-trail"
    aria-label="卡片来源"
    :data-origin-type="trail.type || 'direct'"
  >
    <span class="origin-prefix">来源</span>
    <span v-if="label" class="origin-label">{{ label }}</span>
    <template v-for="(ref, index) in refs" :key="`${ref.ref_type || 'ref'}-${ref.ref_id || ref.id || index}`">
      <span class="origin-separator">/</span>
      <span class="origin-ref" :data-navigable="ref.navigable ? 'true' : 'false'">
        {{ ref.label || ref.id || ref.ref_id || ref.ref_type }}
      </span>
    </template>
  </nav>
</template>

<style scoped>
.origin-trail {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.24rem;
  min-width: 0;
  color: var(--agent-ink-3);
  font-size: 0.74rem;
  line-height: 1.35;
}

.origin-prefix {
  color: var(--agent-ink-3);
  font-family: var(--agent-font-mono);
  font-weight: 800;
}

.origin-label,
.origin-ref {
  min-width: 0;
  overflow-wrap: anywhere;
}

.origin-ref[data-navigable='true'] {
  color: var(--agent-plan);
  font-weight: 750;
}

.origin-separator {
  color: color-mix(in srgb, var(--agent-ink-3) 55%, transparent);
}
</style>
