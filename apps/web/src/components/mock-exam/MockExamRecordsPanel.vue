<script setup>
defineProps({
  historyErrorText: String,
  historyHydratedOnce: Boolean,
  selectedYearHistoryRows: Array,
  selectedYear: [Number, String],
  formatScore: Function,
  formatMinutesCompact: Function
})

defineEmits(['open-result', 'open-review'])
</script>

<template>
  <section class="records-panel task-panel">
    <div class="section-copy">
      <h3>记录</h3>
    </div>

    <div class="tab-panel">
      <div class="task-list">
        <article v-if="historyErrorText && historyHydratedOnce" class="task-item task-alert learn-glass-panel">
          <div class="task-main">
            <strong>{{ historyErrorText }}</strong>
          </div>
        </article>

        <template v-else-if="selectedYearHistoryRows?.length">
          <article v-for="item in selectedYearHistoryRows" :key="item.id" class="task-item timeline-item learn-glass-panel">
            <div class="task-head">
              <div class="task-main">
                <div class="task-heading">
                  <strong>{{ item.year }} 年模考</strong>
                  <div v-if="item.tags?.length" class="record-tags">
                    <span v-for="tag in item.tags" :key="tag.label" class="status-tag" :class="tag.tone">{{ tag.label }}</span>
                  </div>
                </div>
                <p>{{ item.displayDescription }}</p>
                <p v-if="item.durationText">{{ item.durationText }}</p>
              </div>

              <div class="task-actions">
                <template v-if="item.showActions">
                  <button type="button" class="learn-btn learn-btn-secondary" @click="$emit('open-result', item)">
                    {{ item.resultActionLabel }}
                  </button>
                  <button type="button" class="learn-btn btn-ghost" @click="$emit('open-review', item)">
                    {{ item.reviewActionLabel }}
                  </button>
                </template>
              </div>
            </div>

            <div class="task-metrics timeline-metrics">
              <template v-if="item.isAbandoned">
                <div class="record-metric metric-progress">
                  <span>已答</span>
                  <strong>{{ item.answeredCount }}/{{ item.totalCount }}</strong>
                </div>
                <div class="record-metric metric-duration">
                  <span>用时</span>
                  <strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong>
                </div>
              </template>
              <template v-else>
                <div v-if="item.finalScoreReady" class="record-metric metric-total">
                  <span>总分</span>
                  <strong>{{ formatScore(item.finalTotalScore, item.finalTotalPossible) }}</strong>
                </div>
                <div class="record-metric metric-objective">
                  <span>客观题</span>
                  <strong>{{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</strong>
                </div>
                <div class="record-metric metric-subjective">
                  <span>主观题</span>
                  <strong>{{ formatScore(item.subjectiveAwardedScore, item.subjectiveTotalScore) }}</strong>
                </div>
                <div class="record-metric metric-duration">
                  <span>耗时</span>
                  <strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong>
                </div>
              </template>
            </div>
          </article>
        </template>

        <article v-else-if="historyHydratedOnce" class="task-item empty-task learn-glass-panel">
          <div class="task-main">
            <strong>{{ selectedYear }} 年暂无记录</strong>
          </div>
        </article>
      </div>
    </div>
  </section>
</template>

<style scoped>
.task-panel {
  display: grid;
  gap: 20px;
}

.section-copy {
  display: grid;
  gap: 8px;
}

.section-copy h3 {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 800;
  line-height: 1.3;
  color: var(--text-main, #0f172a);
}

.tab-panel {
  display: grid;
}

.task-list {
  display: grid;
  gap: 16px;
}

.task-item {
  display: grid;
  gap: 20px;
  padding: 24px 28px;
  border-radius: 16px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
}

.task-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 24px;
}

.task-main {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.task-main strong {
  color: var(--text-main, #0f172a);
  font-size: 1.15rem;
  font-weight: 800;
}
.task-main p {
  margin: 0;
  color: var(--text-muted, #64748b);
  line-height: 1.6;
}

.task-heading {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.record-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.status-tag {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 800;
  background: rgba(59, 130, 246, 0.1);
  color: #1d4ed8;
}
.status-tag.orange { background: rgba(251, 146, 60, 0.1); color: #c2410c; }
.status-tag.violet { background: rgba(139, 124, 255, 0.1); color: #6d5cf6; }
.status-tag.abandoned { background: rgba(148, 163, 184, 0.14); color: #475569; }
.status-tag.emerald { background: rgba(52, 211, 153, 0.1); color: #047857; }

.task-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.btn-ghost {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  border-radius: 10px;
  border: 1px solid transparent;
  padding: 0 20px;
  font-size: 0.92rem;
  font-weight: 800;
  cursor: pointer;
  transition: transform 0.2s ease, background 0.2s ease;
  background: rgba(239, 246, 255, 0.8);
  color: var(--card-accent-strong, #3b82f6);
  border-color: rgba(191, 219, 254, 0.5);
}
.btn-ghost:hover {
  transform: translateY(-2px);
}

.task-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  padding-top: 20px;
  border-top: 1px solid rgba(226, 232, 240, 0.6);
}

.record-metric {
  min-width: 0;
  display: grid;
  gap: 8px;
}

.task-metrics span {
  color: var(--text-muted, #64748b);
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.task-metrics strong {
  color: var(--text-main, #0f172a);
  font-size: 1.1rem;
  line-height: 1.2;
  font-weight: 800;
}

.metric-total strong {
  color: var(--card-accent, #3b82f6);
  font-size: 1.25rem;
}

.task-alert {
  background: rgba(254, 242, 242, 0.8);
  border-color: rgba(248, 113, 113, 0.2);
}
.task-alert strong {
  color: #dc2626;
}
.empty-task strong {
  color: var(--text-muted, #64748b);
}

@media (max-width: 920px) {
  .task-head {
    grid-template-columns: 1fr;
    display: grid;
    gap: 16px;
  }
  .task-actions {
    width: 100%;
    justify-content: flex-start;
  }
}
@media (max-width: 720px) {
  .task-metrics {
    grid-template-columns: 1fr;
  }
  .task-item {
    padding: 24px;
  }
  .task-actions > * {
    width: 100%;
  }
}
</style>
