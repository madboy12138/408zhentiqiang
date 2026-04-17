<script setup>
defineProps({
  yearCards: {
    type: Array,
    default: () => []
  },
  selectedYear: {
    type: [Number, String],
    default: null
  }
})
defineEmits(['update-selected-year'])
</script>

<template>
  <section class="year-sidebar" aria-label="年份切换">
    <div class="year-nav-shell learn-glass-panel">
      <div v-if="yearCards.length" class="year-nav-scroll learn-soft-scroll">
        <div class="year-nav">
          <button
            v-for="item in yearCards"
            :key="item.year"
            type="button"
            class="year-nav-item"
            :class="[`nav-tone-${item.navTone}`, { active: item.year === selectedYear }]"
            @click="$emit('update-selected-year', item.year)"
          >
            <div class="year-nav-main">
              <div class="year-nav-heading">
                <strong>{{ item.year }}</strong>
                <span class="year-nav-state" :class="[`tone-${item.navTone}`, `variant-${item.navVariant}`]">
                  <span
                    v-if="item.navTone === 'active' || item.navTone === 'processing'"
                    class="year-nav-state-dot"
                    aria-hidden="true"
                  ></span>
                  {{ item.navLabel }}
                </span>
              </div>
              <div class="year-nav-details">
                <span class="year-nav-meta">{{ item.metaText }}</span>
                <span v-if="item.showSelectedScore" class="year-nav-score">
                  <span class="year-nav-score-label">{{ item.selectedScoreLabel }}</span>
                  <strong>{{ item.selectedScoreText }}</strong>
                </span>
              </div>
            </div>
          </button>
        </div>
      </div>
      <div v-else class="state sidebar-empty">年份加载中...</div>
    </div>
  </section>
</template>

<style scoped>
.year-sidebar {
  display: grid;
  gap: 12px;
  min-width: 0;
}

.year-nav-shell {
  padding: 12px;
  overflow: hidden;
  border-radius: 16px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
}

.year-nav-scroll {
  overflow-y: auto;
  overflow-x: hidden;
  max-height: calc(100vh - 180px);
  padding-right: 8px; /* For scrollbar */
}

.year-nav-scroll::-webkit-scrollbar {
  width: 6px;
}
.year-nav-scroll::-webkit-scrollbar-thumb {
  background: rgba(148, 163, 184, 0.4);
  border-radius: 4px;
}

.year-nav {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: 100%;
}

.year-nav-item {
  min-width: 176px;
  display: grid;
  gap: 12px;
  align-content: start;
  padding: 16px 20px;
  text-align: left;
  border: 1px solid transparent;
  border-radius: 12px;
  background: transparent;
  cursor: pointer;
  transition: transform 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
}

.year-nav-item:hover {
  transform: translateY(-2px);
  background: rgba(248, 250, 252, 0.6);
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
}

.year-nav-item.active {
  border-color: rgba(59, 130, 246, 0.3);
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9), rgba(239, 246, 255, 0.7));
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.15);
}

.year-nav-main {
  display: grid;
  gap: 10px;
  min-width: 0;
}

.year-nav-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.year-nav-heading strong {
  color: var(--text-main, #0f172a);
  font-size: 1.15rem;
  line-height: 1;
  font-weight: 800;
}

.year-nav-details {
  display: grid;
  gap: 6px;
}

.year-nav-meta {
  color: #94a3b8;
  font-size: 0.8rem;
  font-weight: 600;
  line-height: 1.45;
}

.year-nav-score {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
  white-space: nowrap;
}

.year-nav-score-label {
  color: #94a3b8;
  font-size: 0.75rem;
  font-weight: 600;
}

.year-nav-score strong {
  color: var(--card-accent-strong, #3b82f6);
  font-size: 0.96rem;
  line-height: 1;
  font-weight: 800;
}

.year-nav-state {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.04);
  color: var(--text-muted, #64748b);
  font-size: 0.75rem;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
}

.year-nav-state.variant-text {
  padding: 0;
  background: transparent;
}

.year-nav-state.tone-active,
.year-nav-state.tone-processing {
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent-strong, #3b82f6);
}

.year-nav-state.tone-review {
  background: rgba(251, 146, 60, 0.1);
  color: #c2410c;
}

.year-nav-state.tone-idle {
  color: var(--text-muted, #64748b);
}

.year-nav-state.tone-neutral {
  color: #374151;
}

.year-nav-state-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  background: currentColor;
  flex: none;
  animation: pulseDot 2s infinite;
}

@keyframes pulseDot {
  0% { transform: scale(0.9); opacity: 0.7; }
  50% { transform: scale(1.2); opacity: 1; }
  100% { transform: scale(0.9); opacity: 0.7; }
}

.sidebar-empty {
  min-height: 140px;
  display: grid;
  place-items: center;
  padding: 24px;
  text-align: center;
  color: var(--text-muted, #64748b);
  border: 2px dashed rgba(148, 163, 184, 0.2);
  border-radius: 16px;
  background: rgba(248, 250, 252, 0.6);
}
@media (max-width: 920px) {
  .year-nav-scroll {
    overflow-x: auto;
    overflow-y: hidden;
    max-height: none;
    padding-bottom: 8px;
    padding-right: 0;
  }
  .year-nav-scroll::-webkit-scrollbar {
    height: 6px;
    width: auto;
  }
  .year-nav {
    flex-direction: row;
    min-width: 100%;
  }
  .year-nav-item {
    min-width: 176px;
  }
}

@media (max-width: 560px) {
  .year-nav-item {
    min-width: 152px;
    padding: 14px 16px;
  }
}
</style>
