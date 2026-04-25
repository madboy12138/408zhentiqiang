<script setup>
import { computed } from 'vue'

const props = defineProps({
  part: {
    type: Object,
    required: true
  },
  disabled: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['select'])

const suggestions = computed(() => {
  return Array.isArray(props.part?.suggestions) ? props.part.suggestions : []
})

function pick(chip) {
  if (props.disabled) return
  emit('select', { ...chip, chip_set_id: props.part?.chip_set_id || '' })
}
</script>

<template>
  <div
    v-if="suggestions.length"
    class="chips-part"
    :data-chip-set-id="part.chip_set_id || ''"
    role="group"
    aria-label="快捷回复"
  >
    <button
      v-for="chip in suggestions"
      :key="chip.id || chip.label"
      type="button"
      class="chip"
      :disabled="disabled"
      :data-chip-id="chip.id || ''"
      @click="pick(chip)"
    >
      <span class="chip-label">{{ chip.label }}</span>
      <span v-if="chip.description" class="chip-description">{{ chip.description }}</span>
    </button>
  </div>
</template>

<style scoped>
.chips-part {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  padding-top: 0.25rem;
}

.chip {
  display: inline-grid;
  gap: 0.12rem;
  min-height: 2rem;
  padding: 0.36rem 0.85rem;
  border: 1px solid var(--agent-line);
  border-radius: 999px;
  background: var(--agent-white);
  color: var(--agent-ink);
  font-size: 0.84rem;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease, color 0.2s ease;
}

.chip-label,
.chip-description {
  line-height: 1.25;
}

.chip-description {
  color: var(--agent-ink-3);
  font-size: 0.72rem;
  font-weight: 500;
}

.chip:hover:not(:disabled) {
  border-color: color-mix(in srgb, var(--agent-plan) 32%, var(--agent-line));
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
}

.chip:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
</style>
