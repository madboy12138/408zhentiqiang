<script setup>
defineProps({
  globalOverviewPanel: {
    type: Object,
    required: true
  }
})
</script>

<template>
  <section class="global-overview-panel learn-glass-panel" aria-label="概览">
    <div class="overview-copy-head">
      <h3>概览</h3>
    </div>

    <div class="global-overview-grid">
      <article class="overview-block tone-blue">
        <div class="overview-heading">
          <span class="overview-icon" aria-hidden="true">
            <svg viewBox="0 0 20 20"><path d="M4.5 14.75h11" /><path d="M5 10.5 8 7.5l2.5 2.5L15 5.5" /></svg>
          </span>
          <span>{{ globalOverviewPanel.progress.label }}</span>
        </div>
        <strong>{{ globalOverviewPanel.progress.value }}</strong>
        <p>{{ globalOverviewPanel.progress.hint }}</p>
        <div class="overview-progress-track" aria-hidden="true">
          <span :style="{ width: `${globalOverviewPanel.progress.percent}%` }"></span>
        </div>
      </article>

      <article class="overview-block tone-orange">
        <div class="overview-heading">
          <span class="overview-icon" aria-hidden="true">
            <svg viewBox="0 0 20 20"><path d="M10 2.5 3.5 6v8L10 17.5 16.5 14V6L10 2.5Z" /><circle cx="10" cy="10" r="2.2" /></svg>
          </span>
          <span>{{ globalOverviewPanel.diagnosis.label }}</span>
        </div>
        <strong>{{ globalOverviewPanel.diagnosis.value }}</strong>
        <p>{{ globalOverviewPanel.diagnosis.detail }}</p>
      </article>

      <article class="overview-block tone-emerald">
        <div class="overview-heading">
          <span class="overview-icon" aria-hidden="true">
            <svg viewBox="0 0 20 20"><path d="M5.25 5.25h9.5v9.5h-9.5z" /><path d="M7.5 10h5" /><path d="M10 7.5v5" /></svg>
          </span>
          <span>{{ globalOverviewPanel.accumulation.label }}</span>
        </div>
        <strong>{{ globalOverviewPanel.accumulation.value }}</strong>
        <p>{{ globalOverviewPanel.accumulation.objectiveText }}</p>
        <p>{{ globalOverviewPanel.accumulation.subjectiveText }}</p>
      </article>
    </div>
  </section>
</template>

<style scoped>
.global-overview-panel {
  display: grid;
  gap: 16px;
  padding: 24px;
  border-radius: 20px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
}

.overview-copy-head h3 {
  margin: 0;
  font-size: 1.1rem;
  color: var(--text-muted, #64748b);
}

.global-overview-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
}

.overview-block {
  min-height: 180px;
  display: grid;
  gap: 14px;
  padding: 24px;
  border-radius: 16px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.7));
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.8));
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.overview-block:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-glass, 0 8px 24px rgba(15, 23, 42, 0.05));
}

.overview-heading {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  color: var(--text-muted, #64748b);
  font-size: 0.85rem;
  font-weight: 700;
}

.overview-icon {
  width: 40px;
  height: 40px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 4px 10px rgba(0,0,0,0.02);
}

.overview-icon svg {
  width: 20px;
  height: 20px;
  stroke: currentColor;
  stroke-width: 2;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.overview-block.tone-blue .overview-icon,
.overview-block.tone-blue strong {
  color: #3b82f6;
}

.overview-block.tone-orange .overview-icon,
.overview-block.tone-orange strong {
  color: #f97316;
}

.overview-block.tone-emerald .overview-icon,
.overview-block.tone-emerald strong {
  color: #10b981;
}

.overview-block strong {
  color: var(--text-main, #0f172a);
  font-size: 2.4rem;
  line-height: 1;
  font-weight: 800;
}

.overview-block p {
  margin: 0;
  color: var(--text-muted, #64748b);
  line-height: 1.6;
}

.overview-progress-track {
  margin-top: auto;
  height: 10px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(226, 232, 240, 0.82);
  box-shadow: inset 0 1px 2px rgba(0,0,0,0.05);
}

.overview-progress-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #3b82f6 0%, #60a5fa 100%);
  transition: width 1s cubic-bezier(0.4, 0, 0.2, 1);
}

@media (max-width: 1100px) {
  .global-overview-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 720px) {
  .global-overview-grid {
    grid-template-columns: 1fr;
  }
}
</style>
