<script setup>
import { computed } from 'vue'
import ExamWorkspaceIllustration from './ExamWorkspaceIllustration.vue'

const props = defineProps({
  card: {
    type: Object,
    default: null
  },
  variant: {
    type: String,
    default: 'selection',
    validator: (value) => ['selection', 'context', 'compact'].includes(value)
  },
  active: {
    type: Boolean,
    default: false
  },
  located: {
    type: Boolean,
    default: false
  },
  showFavorite: {
    type: Boolean,
    default: false
  },
  favoritePressed: {
    type: Boolean,
    default: false
  },
  favoriteLabel: {
    type: String,
    default: '收藏'
  },
  primaryLabel: {
    type: String,
    default: '进入'
  },
  showPrimary: {
    type: Boolean,
    default: true
  }
})

const showActions = computed(() => props.showPrimary || props.showFavorite)

const emit = defineEmits(['primary', 'favorite'])

const resolvedCard = computed(() => props.card || {})
const cardCode = computed(() => String(resolvedCard.value.code || resolvedCard.value.examCode || '').trim())
const title = computed(() => String(resolvedCard.value.title || resolvedCard.value.cardTitle || '').trim())
const subtitle = computed(() => String(resolvedCard.value.subtitle || resolvedCard.value.cardSubtitle || '').trim())
const categoryLabel = computed(() => String(resolvedCard.value.categoryLabel || '').trim())
const iconKey = computed(() => String(resolvedCard.value.iconKey || 'cpu-core').trim() || 'cpu-core')
const accentTone = computed(() => String(resolvedCard.value.accentTone || 'blue').trim() || 'blue')
const accentStyle = computed(() => resolvedCard.value.accentStyle || {})
const isCompact = computed(() => props.variant === 'compact')
const primaryText = computed(() => props.primaryLabel || (props.variant === 'selection' ? '进入' : '切换考试'))

function handlePrimary() {
  emit('primary', cardCode.value)
}

function handleFavorite() {
  emit('favorite', cardCode.value)
}
</script>

<template>
  <article
    class="exam-workspace-card exam-card"
    :class="[
      `variant-${variant}`,
      {
        'is-active': active,
        'is-located': located,
        'is-empty': !cardCode
      }
    ]"
    :style="accentStyle"
  >
    <div class="workspace-card-main">
      <div class="workspace-card-copy">
        <span v-if="categoryLabel" class="workspace-category-label">{{ categoryLabel }}</span>
        <h3>{{ title || '选择考试科目' }}</h3>
        <p v-if="subtitle" class="workspace-card-subtitle">{{ subtitle }}</p>
        <span v-if="located" class="workspace-located-badge">当前分类</span>
      </div>

      <div v-if="!isCompact && cardCode" class="workspace-card-art" :class="`tone-${accentTone}`" aria-hidden="true">
        <ExamWorkspaceIllustration
          :icon-key="iconKey"
          :id-prefix="`workspace-card-${cardCode}`"
          class="card-illustration"
        />
      </div>
    </div>

    <div v-if="showActions" class="workspace-card-actions">
      <button
        v-if="showFavorite"
        type="button"
        class="favorite-toggle"
        :aria-pressed="favoritePressed"
        @click.stop="handleFavorite"
      >
        <svg viewBox="0 0 20 20" aria-hidden="true">
          <path d="M10 2.5 12.3 7l5 .7-3.6 3.5.8 4.9L10 13.9 5.5 16.1l.8-4.9L2.7 7.7l5-.7z" />
        </svg>
        {{ favoriteLabel }}
      </button>

      <button
        v-if="showPrimary"
        type="button"
        class="workspace-primary-button enter-exam-button"
        @click="handlePrimary"
      >
        {{ primaryText }}
      </button>
    </div>
  </article>
</template>

<style scoped>
.exam-workspace-card {
  display: grid;
  gap: 1rem;
  min-height: 240px;
  padding: 1.75rem;
  border-radius: 20px;
  border: 1px solid var(--glass-border, var(--card-border, rgba(148, 163, 184, 0.22)));
  background: var(--glass-panel, var(--card-gradient, rgba(255, 255, 255, 0.94)));
  box-shadow: var(--shadow-glass, 0 18px 42px rgba(15, 23, 42, 0.08));
  color: var(--text-main, #0f172a);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  transition: var(--transition-base, border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease);
}

.exam-workspace-card:hover {
  transform: translateY(-4px) scale(1.01);
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.08), 0 0 0 1px rgba(255,255,255,0.5) inset;
}

.exam-workspace-card.is-active,
.exam-workspace-card.is-located {
  border-color: var(--card-accent, #2563eb);
  background: linear-gradient(135deg, rgba(255,255,255,0.96) 0%, rgba(239,246,255,0.8) 100%);
}

.workspace-card-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 110px;
  gap: 1rem;
  align-items: start;
  position: relative;
  z-index: 1;
}

.workspace-card-copy {
  display: grid;
  gap: 0.32rem;
  min-width: 0;
}

.workspace-category-label {
  color: var(--card-accent, #2563eb);
  font-size: 0.84rem;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.workspace-card-copy h3 {
  margin: 0;
  color: var(--text-main, #0f172a);
  font-size: 1.5rem;
  font-weight: 800;
  line-height: 1.2;
  overflow-wrap: anywhere;
}

.workspace-card-subtitle {
  margin: 0;
  color: var(--text-muted, #64748b);
  font-size: 0.95rem;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.workspace-located-badge {
  display: inline-flex;
  width: fit-content;
  padding: 0.35rem 0.65rem;
  border-radius: 8px;
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent, #2563eb);
  font-size: 0.8rem;
  font-weight: 700;
}

.workspace-card-art {
  display: grid;
  place-items: center;
  min-height: 108px;
  animation: workspace-card-float 6s ease-in-out infinite;
}

@keyframes workspace-card-float {
  0% { transform: translateY(0); }
  50% { transform: translateY(-8px); }
  100% { transform: translateY(0); }
}

.card-illustration {
  width: min(100%, 110px);
  height: auto;
  filter: drop-shadow(0 10px 15px rgba(0,0,0,0.05));
}

.workspace-card-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-top: auto;
  padding-top: 1rem;
  border-top: 1px solid rgba(148, 163, 184, 0.15);
}

.favorite-toggle,
.workspace-primary-button {
  cursor: pointer;
  transition: var(--transition-base, background-color 0.2s ease, color 0.2s ease, transform 0.2s ease);
}

.favorite-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0.4rem 0.6rem;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--text-muted, #64748b);
  font-size: 14px;
  font-weight: 600;
}

.favorite-toggle:hover {
  background: rgba(241, 245, 249, 0.8);
  color: var(--card-accent, #2563eb);
}

.favorite-toggle[aria-pressed='true'] {
  color: var(--card-accent, #2563eb);
}

.favorite-toggle svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 2.2;
}

.workspace-primary-button {
  min-height: 38px;
  padding: 0 20px;
  border: 0;
  border-radius: 10px;
  background: linear-gradient(135deg, var(--card-accent, #2563eb) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  color: #ffffff;
  font-size: 14px;
  font-weight: 700;
  box-shadow: 0 4px 14px rgba(59, 130, 246, 0.25);
}

.workspace-primary-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(59, 130, 246, 0.35);
  background: linear-gradient(135deg, var(--card-illustration-end, #2563eb) 0%, var(--card-accent, #2563eb) 100%);
}

.variant-context {
  min-height: auto;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  padding: 1.2rem 1.35rem;
  border-radius: 18px;
}

.variant-context .workspace-card-main {
  grid-template-columns: minmax(0, 1fr) 92px;
  align-items: center;
}

.variant-context .workspace-card-copy h3 {
  font-size: 1.2rem;
}

.variant-context .workspace-card-actions {
  align-self: stretch;
  justify-content: flex-end;
  margin-top: 0;
  padding-top: 0;
  border-top: 0;
}

.variant-context .workspace-card-art {
  min-height: 78px;
}

.variant-context .card-illustration {
  width: 88px;
}

.variant-compact {
  min-height: auto;
  gap: 0.65rem;
  padding: 0.75rem 0.8rem;
  border-radius: var(--agent-radius-sm, 10px);
  border-color: color-mix(in srgb, var(--card-accent, #2563eb) 22%, var(--agent-line, rgba(148, 163, 184, 0.22)));
  background: var(--agent-paper, rgba(248, 250, 252, 0.92));
  box-shadow: none;
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
}

.variant-compact:hover {
  transform: none;
  box-shadow: none;
}

.variant-compact .workspace-card-main {
  grid-template-columns: minmax(0, 1fr);
}

.variant-compact .workspace-card-copy {
  gap: 0.18rem;
}

.variant-compact .workspace-category-label {
  font-size: 0.76rem;
}

.variant-compact .workspace-card-copy h3 {
  font-size: 0.98rem;
}

.variant-compact .workspace-card-subtitle {
  font-size: 0.82rem;
}

.variant-compact .workspace-card-actions {
  justify-content: flex-start;
  padding-top: 0.55rem;
}

.variant-compact .workspace-primary-button {
  min-height: 2.15rem;
  padding: 0 0.75rem;
  border-radius: 8px;
  font-size: 0.82rem;
}

.exam-workspace-card.is-empty {
  border-style: dashed;
}

@media (max-width: 720px) {
  .exam-workspace-card,
  .variant-context {
    grid-template-columns: 1fr;
  }

  .workspace-card-main,
  .variant-context .workspace-card-main {
    grid-template-columns: 1fr;
  }

  .workspace-card-actions,
  .variant-context .workspace-card-actions {
    align-items: stretch;
    flex-direction: column;
  }

  .favorite-toggle,
  .workspace-primary-button {
    width: 100%;
    justify-content: center;
  }
}
</style>
