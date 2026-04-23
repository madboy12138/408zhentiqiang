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
  emit('select', chip)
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
      {{ chip.label }}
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
  min-height: 2rem;
  padding: 0 0.85rem;
  border: 1px solid rgba(148, 163, 184, 0.36);
  border-radius: 999px;
  background: #ffffff;
  color: #0f172a;
  font-size: 0.84rem;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease, color 0.2s ease;
}

.chip:hover:not(:disabled) {
  border-color: rgba(37, 99, 235, 0.42);
  background: #eff6ff;
  color: #1d4ed8;
}

.chip:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
</style>
