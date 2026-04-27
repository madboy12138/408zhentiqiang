<script setup>
import { computed } from 'vue'
import OriginTrail from './OriginTrail.vue'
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
  versionBadge: { type: String, default: '' },
  focusHint: { type: Boolean, default: false },
  originTrail: {
    type: Object,
    default: null
  }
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
  versionBadge: props.versionBadge || summary.value.versionBadge || '',
  originTrail: props.originTrail || summary.value.originTrail
}))
</script>

<template>
  <button
    type="button"
    class="card-summary-tile"
    :data-tone="resolved.tone"
    :data-expanded="expanded"
    :data-deprecated="resolved.deprecated"
    :data-focus-hint="focusHint"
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
    <OriginTrail
      v-if="resolved.originTrail?.hasOrigin"
      class="summary-origin"
      :trail="resolved.originTrail"
    />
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
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-md);
  background: var(--agent-white);
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.card-summary-tile:hover {
  transform: translateY(-1px);
  border-color: color-mix(in srgb, var(--agent-line) 70%, var(--agent-ink-3));
  box-shadow: var(--agent-shadow-card);
}

.card-summary-tile:focus-visible {
  outline: none;
  border-color: var(--agent-plan);
  box-shadow: 0 0 0 3px rgba(24, 95, 165, 0.12);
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
  border-radius: 6px;
  background: var(--agent-line-2);
  color: var(--agent-ink);
  font-family: var(--agent-font-mono);
  font-size: 0.74rem;
  font-weight: 800;
}

.card-summary-tile[data-tone='plan'] .summary-kicker {
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
}

.card-summary-tile[data-tone='test'] .summary-kicker {
  background: var(--agent-test-bg);
  color: var(--agent-test);
}

.card-summary-tile[data-tone='reading'] .summary-kicker {
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.card-summary-tile[data-tone='review'] .summary-kicker {
  background: var(--agent-note-bg);
  color: var(--agent-note);
}

.card-summary-tile[data-tone='wrong'] .summary-kicker {
  background: var(--agent-wrong-bg);
  color: var(--agent-wrong);
}

.summary-meta {
  color: var(--agent-ink-3);
  font-family: var(--agent-font-mono);
  font-size: 0.76rem;
  font-weight: 700;
}

.summary-title {
  margin: 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1rem;
  font-weight: 650;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.summary-subtitle {
  margin: 0;
  color: var(--agent-ink-3);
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
  border-radius: 999px;
  background: var(--agent-ink);
  color: var(--agent-paper);
  font-size: 0.8rem;
  font-weight: 800;
  white-space: nowrap;
}

.summary-cta[data-tone='warning'] {
  background: var(--agent-test);
}

.summary-cta[data-tone='neutral'] {
  background: var(--agent-white);
  color: var(--agent-ink);
  border: 1px solid var(--agent-line);
}

.card-summary-tile[data-expanded='true'] {
  border-color: color-mix(in srgb, var(--agent-plan) 32%, var(--agent-line));
  box-shadow: var(--agent-shadow-card);
}

.card-summary-tile[data-focus-hint='true'] {
  border-color: color-mix(in srgb, var(--agent-plan) 48%, var(--agent-line));
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--agent-plan) 14%, transparent), var(--agent-shadow-card);
}

.card-summary-tile[data-deprecated='true'] {
  background: var(--agent-paper);
  border-style: dashed;
}

.card-summary-tile[data-deprecated='true'] .summary-title {
  color: var(--agent-ink-3);
  font-weight: 700;
}

.summary-flag {
  display: inline-flex;
  align-items: center;
  height: 1rem;
  margin-left: 0.35rem;
  padding: 0 0.38rem;
  border-radius: 999px;
  background: var(--agent-line-2);
  color: var(--agent-ink-3);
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
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
  font-size: 0.66rem;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.card-summary-tile[data-version-flag='updated'] {
  border-left: 3px solid var(--agent-plan);
  background: linear-gradient(to right, rgba(24, 95, 165, 0.06), var(--agent-white) 28%);
}
</style>
