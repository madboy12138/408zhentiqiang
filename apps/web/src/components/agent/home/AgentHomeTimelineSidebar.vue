<script setup>
import { computed } from 'vue'
import AgentSidebarAccountDock from './AgentSidebarAccountDock.vue'

const props = defineProps({
  activeItemId: {
    type: String,
    default: ''
  },
  filterType: {
    type: String,
    default: 'all'
  },
  groups: {
    type: Array,
    default: () => []
  },
  isLoggedIn: {
    type: Boolean,
    default: false
  },
  loading: {
    type: Boolean,
    default: false
  },
  query: {
    type: String,
    default: ''
  },
  userName: {
    type: String,
    default: ''
  },
  userAccount: {
    type: String,
    default: ''
  },
  userAvatar: {
    type: String,
    default: ''
  },
  userIdentityLabel: {
    type: String,
    default: ''
  }
})

const emit = defineEmits([
  'select',
  'update:filterType',
  'update:query',
  'reconnect',
  'new-conversation',
  'login',
  'add-account',
  'open-settings',
  'logout'
])

const iconFilters = [
  { value: 'plan', label: '计划', tone: 'plan' },
  { value: 'test', label: '测试', tone: 'test' },
  { value: 'reading', label: '网课', tone: 'reading' },
  { value: 'review', label: '复盘', tone: 'review' },
  { value: 'wrong', label: '错题', tone: 'wrong' }
]

const itemCount = computed(() => {
  return props.groups.reduce((sum, group) => sum + (Array.isArray(group.items) ? group.items.length : 0), 0)
})

function updateQuery(event) {
  emit('update:query', event.target.value)
}
</script>

<template>
  <aside class="agent-timeline-sidebar" aria-label="学习助手时间线">
    <header class="sidebar-head">
      <h2>学习助手</h2>
      <button
        type="button"
        class="sidebar-action"
        :disabled="loading || !isLoggedIn"
        @click="emit('new-conversation')"
      >
        <span class="plus" aria-hidden="true">+</span>
        <span>新对话</span>
      </button>
    </header>

    <label class="timeline-search">
      <span class="search-icon" aria-hidden="true">
        <svg viewBox="0 0 16 16" width="14" height="14">
          <circle cx="7" cy="7" r="4.6" fill="none" stroke="currentColor" stroke-width="1.4" />
          <line x1="10.4" y1="10.4" x2="13.4" y2="13.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
        </svg>
      </span>
      <input
        :value="query"
        type="search"
        placeholder="搜索卡片"
        aria-label="搜索卡片"
        @input="updateQuery"
      >
    </label>

    <nav class="timeline-filters" aria-label="卡片类型筛选">
      <button
        type="button"
        class="chip chip-all"
        :class="{ active: filterType === 'all' }"
        @click="emit('update:filterType', 'all')"
      >
        全部
      </button>
      <button
        v-for="filter in iconFilters"
        :key="filter.value"
        type="button"
        class="chip chip-icon"
        :class="[`tone-${filter.tone}`, { active: filterType === filter.value }]"
        :title="filter.label"
        :aria-label="filter.label"
        @click="emit('update:filterType', filter.value)"
      >
        <span class="chip-glyph" aria-hidden="true">
          <svg v-if="filter.tone === 'plan'" viewBox="0 0 16 16" width="13" height="13">
            <rect x="3" y="2.5" width="10" height="11" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.2" />
            <line x1="5.5" y1="6" x2="10.5" y2="6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
            <line x1="5.5" y1="9" x2="10.5" y2="9" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
            <line x1="5.5" y1="12" x2="8.5" y2="12" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
          </svg>
          <svg v-else-if="filter.tone === 'test'" viewBox="0 0 16 16" width="13" height="13">
            <path d="M9.4 1.5 L4 9 H7.4 L6.4 14.5 L12 7 H8.6 Z" fill="currentColor" />
          </svg>
          <svg v-else-if="filter.tone === 'reading'" viewBox="0 0 16 16" width="13" height="13">
            <rect x="2" y="3.5" width="12" height="9" rx="1.6" fill="none" stroke="currentColor" stroke-width="1.2" />
            <path d="M7 6.5 L10.2 8 L7 9.5 Z" fill="currentColor" />
          </svg>
          <svg v-else-if="filter.tone === 'review'" viewBox="0 0 16 16" width="13" height="13">
            <path d="M12.4 5.6 A4.4 4.4 0 1 0 12.7 9.8" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
            <path d="M12.5 2.5 V5.8 H9.2" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          <svg v-else-if="filter.tone === 'wrong'" viewBox="0 0 16 16" width="13" height="13">
            <path d="M3.5 2.5 H12.5 V13.5 L8 11 L3.5 13.5 Z" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round" />
            <line x1="6.6" y1="5.5" x2="9.4" y2="8.3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
            <line x1="9.4" y1="5.5" x2="6.6" y2="8.3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
          </svg>
        </span>
      </button>
    </nav>

    <div class="timeline-list learn-soft-scroll">
      <p v-if="!itemCount" class="timeline-empty">当前会话暂无可归档卡片</p>

      <section
        v-for="group in groups"
        :key="group.label"
        class="timeline-group"
        :data-pinned="group.pinned ? 'true' : 'false'"
      >
        <h3>
          <span v-if="group.pinned" class="group-pin" aria-label="已锚定">
            <svg viewBox="0 0 16 16" width="11" height="11" aria-hidden="true">
              <path d="M10.6 1.8 13.4 4.6 11 6 10.2 10 8.2 8 4.6 11.6 3.2 10.2 6.8 6.6 4.8 4.6 8.8 3.8 Z" fill="currentColor" />
            </svg>
          </span>
          {{ group.label }}
        </h3>
        <button
          v-for="item in group.items"
          :key="item.id"
          type="button"
          class="timeline-item"
          :class="{ active: activeItemId === item.id }"
          :data-tone="item.tone"
          @click="emit('select', item)"
        >
          <span class="timeline-rail" aria-hidden="true">
            <span class="timeline-marker"></span>
          </span>
          <span class="timeline-card">
            <span class="timeline-meta-row">
              <span class="timeline-tag">
                <span class="tag-glyph" aria-hidden="true">
                  <svg v-if="item.tone === 'plan'" viewBox="0 0 16 16" width="11" height="11">
                    <rect x="3" y="2.5" width="10" height="11" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.2" />
                    <line x1="5.5" y1="6" x2="10.5" y2="6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
                    <line x1="5.5" y1="9" x2="10.5" y2="9" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
                    <line x1="5.5" y1="12" x2="8.5" y2="12" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
                  </svg>
                  <svg v-else-if="item.tone === 'test'" viewBox="0 0 16 16" width="11" height="11">
                    <path d="M9.4 1.5 L4 9 H7.4 L6.4 14.5 L12 7 H8.6 Z" fill="currentColor" />
                  </svg>
                  <svg v-else-if="item.tone === 'reading'" viewBox="0 0 16 16" width="11" height="11">
                    <rect x="2" y="3.5" width="12" height="9" rx="1.6" fill="none" stroke="currentColor" stroke-width="1.2" />
                    <path d="M7 6.5 L10.2 8 L7 9.5 Z" fill="currentColor" />
                  </svg>
                  <svg v-else-if="item.tone === 'review'" viewBox="0 0 16 16" width="11" height="11">
                    <path d="M12.4 5.6 A4.4 4.4 0 1 0 12.7 9.8" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" />
                    <path d="M12.5 2.5 V5.8 H9.2" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" />
                  </svg>
                  <svg v-else-if="item.tone === 'wrong'" viewBox="0 0 16 16" width="11" height="11">
                    <path d="M3.5 2.5 H12.5 V13.5 L8 11 L3.5 13.5 Z" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round" />
                    <line x1="6.6" y1="5.5" x2="9.4" y2="8.3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
                    <line x1="9.4" y1="5.5" x2="6.6" y2="8.3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" />
                  </svg>
                  <svg v-else viewBox="0 0 16 16" width="11" height="11">
                    <circle cx="8" cy="8" r="3.2" fill="currentColor" />
                  </svg>
                </span>
                <span>{{ item.typeLabel }}</span>
              </span>
              <time>{{ item.timeLabel }}</time>
            </span>
            <strong class="timeline-title">{{ item.title }}</strong>
            <span v-if="item.subtitle" class="timeline-subtitle">{{ item.subtitle }}</span>
          </span>
        </button>
      </section>
    </div>

    <AgentSidebarAccountDock
      class="sidebar-account-dock"
      :is-logged-in="isLoggedIn"
      :user-name="userName"
      :user-account="userAccount"
      :user-avatar="userAvatar"
      :identity-label="userIdentityLabel"
      @login="emit('login')"
      @add-account="emit('add-account')"
      @open-settings="emit('open-settings')"
      @logout="emit('logout')"
    />
  </aside>
</template>

<style scoped>
.agent-timeline-sidebar {
  display: grid;
  grid-template-rows: auto auto auto minmax(0, 1fr) auto;
  gap: 0.7rem;
  min-height: 0;
  padding: 0.95rem 0.85rem 0.85rem;
  border: 1px solid #ece6da;
  border-radius: 14px;
  background: #ffffff;
  color: #111827;
}

.sidebar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
  padding: 0.05rem 0.1rem 0.15rem;
}

.sidebar-head h2 {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 800;
  line-height: 1.2;
  letter-spacing: 0;
  color: #111827;
}

.sidebar-action {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  min-height: 1.95rem;
  padding: 0 0.78rem;
  border: 1px solid #111827;
  border-radius: 999px;
  background: #111827;
  color: #ffffff;
  font-size: 0.78rem;
  font-weight: 700;
  cursor: pointer;
  transition: transform 0.15s ease, opacity 0.15s ease;
}

.sidebar-action:hover:not(:disabled) {
  transform: translateY(-1px);
}

.sidebar-action:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.sidebar-action .plus {
  font-size: 0.95rem;
  line-height: 1;
  margin-top: -1px;
}

.timeline-search {
  position: relative;
  display: block;
}

.timeline-search .search-icon {
  position: absolute;
  top: 50%;
  left: 0.65rem;
  transform: translateY(-50%);
  display: inline-flex;
  color: #94a3b8;
  pointer-events: none;
}

.timeline-search input {
  width: 100%;
  min-height: 2.25rem;
  padding: 0 0.7rem 0 1.95rem;
  border: 1px solid #ece6da;
  border-radius: 10px;
  background: #f7f4ec;
  color: #111827;
  font: inherit;
  font-size: 0.86rem;
}

.timeline-search input::placeholder {
  color: #9ca3af;
}

.timeline-search input:focus {
  outline: none;
  border-color: #2563eb;
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
}

.timeline-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.32rem;
}

.chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 1.85rem;
  border: 1px solid transparent;
  border-radius: 8px;
  background: #f3eee4;
  color: #4b5563;
  font-size: 0.76rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.chip-all {
  padding: 0 0.78rem;
}

.chip-icon {
  width: 1.85rem;
  padding: 0;
}

.chip:hover:not(.active) {
  background: #ece5d6;
}

.chip.active {
  border-color: #111827;
  background: #111827;
  color: #ffffff;
}

.chip.tone-plan { color: #185fa5; }
.chip.tone-test { color: #d35a00; }
.chip.tone-reading { color: #0d8a5f; }
.chip.tone-review { color: #534ab7; }
.chip.tone-wrong { color: #b1431b; }

.chip.active.tone-plan,
.chip.active.tone-test,
.chip.active.tone-reading,
.chip.active.tone-review,
.chip.active.tone-wrong {
  color: #ffffff;
}

.chip-glyph {
  display: inline-flex;
}

.timeline-list {
  min-height: 0;
  overflow: auto;
  padding: 0.05rem 0.05rem 0.25rem;
}

.timeline-empty {
  margin: 0;
  padding: 1rem 0.75rem;
  border: 1px dashed #d9d2c8;
  border-radius: 10px;
  background: #f8f5ef;
  color: #6b7280;
  font-size: 0.84rem;
  text-align: center;
}

.timeline-group {
  display: grid;
  gap: 0.32rem;
  padding-bottom: 0.55rem;
}

.timeline-group h3 {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  position: sticky;
  top: 0;
  z-index: 1;
  margin: 0;
  padding: 0.32rem 0.15rem 0.22rem;
  background: #ffffff;
  color: #94a3b8;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.01em;
}

.timeline-group[data-pinned='true'] {
  padding: 0.35rem 0.45rem 0.55rem;
  margin-bottom: 0.3rem;
  border-left: 3px solid #2563eb;
  background: linear-gradient(180deg, rgba(37, 99, 235, 0.06) 0%, rgba(37, 99, 235, 0) 80%);
  border-radius: 0 8px 8px 0;
}

.timeline-group[data-pinned='true'] h3 {
  background: transparent;
  color: #1d4ed8;
  letter-spacing: 0.04em;
}

.group-pin {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #2563eb;
}

.timeline-item {
  position: relative;
  width: 100%;
  display: grid;
  grid-template-columns: 0.85rem minmax(0, 1fr);
  gap: 0.55rem;
  padding: 0.5rem 0.55rem 0.6rem;
  border: 1px solid transparent;
  border-radius: 10px;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.timeline-item:hover {
  background: #f7f4ec;
}

.timeline-item.active {
  border-color: #c7dcfb;
  background: #eaf2fe;
}

.timeline-rail {
  position: relative;
  display: block;
  width: 100%;
  align-self: stretch;
}

.timeline-rail::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: -0.55rem;
  left: 50%;
  width: 1px;
  background: #e5e0d8;
  transform: translateX(-50%);
}

.timeline-group .timeline-item:last-child .timeline-rail::before {
  bottom: 1.65rem;
}

.timeline-marker {
  position: absolute;
  top: 0.45rem;
  left: 50%;
  transform: translateX(-50%);
  width: 0.55rem;
  height: 0.55rem;
  border: 2px solid #ffffff;
  border-radius: 999px;
  background: #94a3b8;
  box-shadow: 0 0 0 1px #d9d3c6;
  z-index: 1;
}

.timeline-item[data-tone='plan'] .timeline-marker { background: #185fa5; }
.timeline-item[data-tone='test'] .timeline-marker { background: #d35a00; }
.timeline-item[data-tone='reading'] .timeline-marker { background: #0d8a5f; }
.timeline-item[data-tone='review'] .timeline-marker { background: #534ab7; }
.timeline-item[data-tone='wrong'] .timeline-marker { background: #b1431b; }

.timeline-item.active .timeline-marker {
  box-shadow: 0 0 0 2px #c7dcfb;
}

.timeline-card {
  display: grid;
  gap: 0.18rem;
  min-width: 0;
}

.timeline-meta-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.45rem;
  min-width: 0;
}

.timeline-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.24rem;
  font-size: 0.72rem;
  font-weight: 700;
  color: #6b7280;
}

.timeline-item[data-tone='plan'] .timeline-tag { color: #185fa5; }
.timeline-item[data-tone='test'] .timeline-tag { color: #d35a00; }
.timeline-item[data-tone='reading'] .timeline-tag { color: #0d8a5f; }
.timeline-item[data-tone='review'] .timeline-tag { color: #534ab7; }
.timeline-item[data-tone='wrong'] .timeline-tag { color: #b1431b; }

.tag-glyph {
  display: inline-flex;
}

.timeline-meta-row time {
  flex: 0 0 auto;
  color: #94a3b8;
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
}

.timeline-title {
  font-size: 0.86rem;
  font-weight: 700;
  line-height: 1.35;
  color: #111827;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.timeline-subtitle {
  font-size: 0.74rem;
  color: #6b7280;
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-account-dock {
  margin-top: 0.1rem;
  padding-top: 0.55rem;
  border-top: 1px solid #f0ebde;
}

@media (max-width: 960px) {
  .agent-timeline-sidebar {
    grid-template-rows: auto auto auto auto auto;
  }

  .timeline-list {
    max-height: 18rem;
  }
}
</style>
