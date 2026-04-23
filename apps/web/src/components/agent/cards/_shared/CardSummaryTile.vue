<script setup>
import { computed } from 'vue'
import { getCardSummary } from './cardSummary'

const props = defineProps({
  card: {
    type: Object,
    required: true
  },
  expanded: {
    type: Boolean,
    default: false
  },
  kicker: { type: String, default: '' },
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  durationLabel: { type: String, default: '' },
  ctaLabel: { type: String, default: '' },
  ctaTone: { type: String, default: '' },
  tone: { type: String, default: '' },
  deprecated: { type: Boolean, default: null },
  versionBadge: { type: String, default: '' }
})

const emit = defineEmits(['toggle'])

const summary = computed(() => getCardSummary(props.card))
const resolved = computed(() => ({
  kicker: props.kicker || summary.value.kicker,
  title: props.title || summary.value.title,
  subtitle: props.subtitle || summary.value.subtitle,
  durationLabel: props.durationLabel || summary.value.durationLabel,
  ctaLabel: props.ctaLabel || summary.value.ctaLabel,
  ctaTone: props.ctaTone || summary.value.ctaTone,
  tone: props.tone || summary.value.tone,
  deprecated: props.deprecated !== null ? props.deprecated : summary.value.deprecated,
  versionBadge: props.versionBadge || summary.value.versionBadge || ''
}))
</script>

<template>
  <button
    type="button"
    class="card-summary-tile"
    :data-tone="resolved.tone"
    :data-expanded="expanded"
    :data-deprecated="resolved.deprecated"
    :data-version-flag="resolved.versionBadge ? 'updated' : ''"
    :aria-expanded="expanded"
    @click="emit('toggle')"
  >
    <header class="summary-head">
      <span class="summary-kicker">
        {{ resolved.kicker }}
        <span v-if="resolved.versionBadge" class="summary-version">{{ resolved.versionBadge }}</span>
        <span v-if="resolved.deprecated" class="summary-flag">过渡</span>
      </span>
      <span v-if="resolved.durationLabel" class="summary-meta">{{ resolved.durationLabel }}</span>
    </header>
    <h3 class="summary-title">{{ resolved.title }}</h3>
    <p v-if="resolved.subtitle && !resolved.deprecated" class="summary-subtitle">{{ resolved.subtitle }}</p>
    <slot name="body" />
    <footer class="summary-foot">
      <slot name="cta">
        <span class="summary-cta" :data-tone="resolved.ctaTone">{{ resolved.ctaLabel }} →</span>
      </slot>
    </footer>
  </button>
</template>

<style scoped>
.card-summary-tile {
  width: 100%;
  max-width: 280px;
  display: grid;
  gap: 0.45rem;
  padding: 0.85rem 0.9rem;
  border: 1px solid #ebe5dc;
  border-radius: 12px;
  background: #ffffff;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.card-summary-tile:hover {
  transform: translateY(-1px);
  border-color: #d8d1c7;
  box-shadow: 0 4px 14px rgba(17, 24, 39, 0.06);
}

.card-summary-tile:focus-visible {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
}

.summary-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.55rem;
}

.summary-kicker {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.22rem 0.5rem;
  border-radius: 999px;
  background: #f1eee7;
  color: #111827;
  font-size: 0.74rem;
  font-weight: 800;
}

.card-summary-tile[data-tone='plan'] .summary-kicker {
  background: rgba(29, 158, 117, 0.14);
  color: #15704f;
}

.card-summary-tile[data-tone='test'] .summary-kicker {
  background: rgba(216, 90, 48, 0.14);
  color: #b3451f;
}

.card-summary-tile[data-tone='reading'] .summary-kicker {
  background: rgba(29, 158, 117, 0.14);
  color: #15704f;
}

.card-summary-tile[data-tone='review'] .summary-kicker {
  background: rgba(83, 74, 183, 0.14);
  color: #3f359b;
}

.card-summary-tile[data-tone='wrong'] .summary-kicker {
  background: rgba(99, 153, 34, 0.14);
  color: #4c761b;
}

.summary-meta {
  color: #6b7280;
  font-size: 0.76rem;
  font-weight: 700;
}

.summary-title {
  margin: 0;
  color: #111827;
  font-size: 0.96rem;
  font-weight: 800;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.summary-subtitle {
  margin: 0;
  color: #4b5563;
  font-size: 0.82rem;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.summary-foot {
  display: flex;
  justify-content: flex-end;
  padding-top: 0.2rem;
}

.summary-cta {
  display: inline-flex;
  align-items: center;
  min-height: 2rem;
  padding: 0 0.72rem;
  border-radius: 8px;
  background: #111827;
  color: #ffffff;
  font-size: 0.8rem;
  font-weight: 800;
  white-space: nowrap;
}

.summary-cta[data-tone='warning'] {
  background: #ea580c;
}

.summary-cta[data-tone='neutral'] {
  background: #ffffff;
  color: #111827;
  border: 1px solid #d8d1c7;
}

.card-summary-tile[data-expanded='true'] {
  display: none;
}

.card-summary-tile[data-deprecated='true'] {
  background: #f8f6f1;
  border-style: dashed;
}

.card-summary-tile[data-deprecated='true'] .summary-title {
  color: #4b5563;
  font-weight: 700;
}

.summary-flag {
  display: inline-flex;
  align-items: center;
  height: 1rem;
  margin-left: 0.35rem;
  padding: 0 0.38rem;
  border-radius: 999px;
  background: rgba(100, 116, 139, 0.18);
  color: #475569;
  font-size: 0.66rem;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.summary-version {
  display: inline-flex;
  align-items: center;
  height: 1rem;
  margin-left: 0.35rem;
  padding: 0 0.42rem;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.14);
  color: #1d4ed8;
  font-size: 0.66rem;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.card-summary-tile[data-version-flag='updated'] {
  border-left: 3px solid #2563eb;
  background: linear-gradient(to right, rgba(37, 99, 235, 0.05), #ffffff 28%);
}
</style>
