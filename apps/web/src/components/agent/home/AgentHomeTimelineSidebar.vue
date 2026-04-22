<script setup>
import { computed } from 'vue'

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
  userLabel: {
    type: String,
    default: '未登录'
  }
})

const emit = defineEmits(['select', 'update:filterType', 'update:query', 'reconnect', 'login'])

const filters = [
  { value: 'all', label: '全部' },
  { value: 'plan', label: '计划' },
  { value: 'test', label: '测试' },
  { value: 'reading', label: '阅读' },
  { value: 'review', label: '复盘' },
  { value: 'wrong', label: '错题' }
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
      <div>
        <p class="sidebar-kicker">Agent</p>
        <h2>学习助手</h2>
      </div>
      <button
        v-if="isLoggedIn"
        type="button"
        class="sidebar-action"
        :disabled="loading"
        @click="emit('reconnect')"
      >
        {{ loading ? '准备中' : '重连' }}
      </button>
      <button v-else type="button" class="sidebar-action" @click="emit('login')">登录</button>
    </header>

    <label class="timeline-search">
      <span>搜索卡片</span>
      <input
        :value="query"
        type="search"
        placeholder="搜索标题或内容"
        @input="updateQuery"
      >
    </label>

    <nav class="timeline-filters" aria-label="卡片类型筛选">
      <button
        v-for="filter in filters"
        :key="filter.value"
        type="button"
        :class="{ active: filterType === filter.value }"
        @click="emit('update:filterType', filter.value)"
      >
        {{ filter.label }}
      </button>
    </nav>

    <section class="sidebar-user" aria-label="当前账号">
      <span class="user-dot" :data-active="isLoggedIn"></span>
      <div>
        <p>{{ userLabel }}</p>
        <span>{{ itemCount }} 张卡片</span>
      </div>
    </section>

    <div class="timeline-list learn-soft-scroll">
      <p v-if="!itemCount" class="timeline-empty">当前会话暂无可归档卡片</p>

      <section v-for="group in groups" :key="group.label" class="timeline-group">
        <h3>{{ group.label }}</h3>
        <button
          v-for="item in group.items"
          :key="item.id"
          type="button"
          class="timeline-item"
          :class="{ active: activeItemId === item.id }"
          :data-tone="item.tone"
          @click="emit('select', item)"
        >
          <span class="timeline-marker"></span>
          <span class="timeline-copy">
            <span class="timeline-row">
              <strong>{{ item.title }}</strong>
              <time>{{ item.timeLabel }}</time>
            </span>
            <span class="timeline-meta">
              <span>{{ item.typeLabel }}</span>
              <span>{{ item.subtitle }}</span>
            </span>
          </span>
        </button>
      </section>
    </div>
  </aside>
</template>

<style scoped>
.agent-timeline-sidebar {
  display: grid;
  grid-template-rows: auto auto auto auto minmax(0, 1fr);
  gap: 0.78rem;
  min-height: 0;
  padding: 0.9rem;
  border: 1px solid #e5e0d8;
  border-radius: 8px;
  background: #fffdf8;
  color: #111827;
}

.sidebar-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.sidebar-kicker {
  margin: 0;
  color: #6b7280;
  font-size: 0.72rem;
  font-weight: 800;
}

.sidebar-head h2 {
  margin: 0.15rem 0 0;
  font-size: 1rem;
  line-height: 1.25;
  letter-spacing: 0;
}

.sidebar-action {
  min-height: 2rem;
  padding: 0 0.72rem;
  border: 1px solid #111827;
  border-radius: 8px;
  background: #111827;
  color: #ffffff;
  font-size: 0.78rem;
  font-weight: 800;
  cursor: pointer;
}

.sidebar-action:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

.timeline-search {
  display: grid;
  gap: 0.35rem;
}

.timeline-search span {
  color: #6b7280;
  font-size: 0.76rem;
  font-weight: 700;
}

.timeline-search input {
  width: 100%;
  min-height: 2.4rem;
  padding: 0 0.72rem;
  border: 1px solid #ebe5dc;
  border-radius: 8px;
  background: #f7f4ee;
  color: #111827;
  font: inherit;
  font-size: 0.88rem;
}

.timeline-search input:focus {
  outline: none;
  border-color: #2563eb;
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
}

.timeline-filters {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.42rem;
}

.timeline-filters button {
  min-height: 1.95rem;
  border: 1px solid transparent;
  border-radius: 8px;
  background: #f1eee7;
  color: #374151;
  font-size: 0.75rem;
  font-weight: 800;
  cursor: pointer;
}

.timeline-filters button.active {
  border-color: #111827;
  background: #111827;
  color: #ffffff;
}

.sidebar-user {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0.55rem;
  align-items: center;
  padding: 0.7rem;
  border: 1px solid #ebe5dc;
  border-radius: 8px;
  background: #ffffff;
}

.user-dot {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 999px;
  background: #9ca3af;
}

.user-dot[data-active='true'] {
  background: #1d9e75;
}

.sidebar-user p,
.timeline-empty {
  margin: 0;
}

.sidebar-user p {
  color: #111827;
  font-size: 0.86rem;
  font-weight: 800;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-user span {
  color: #6b7280;
  font-size: 0.76rem;
}

.timeline-list {
  min-height: 0;
  overflow: auto;
  padding: 0.1rem 0.15rem 0.2rem 0;
}

.timeline-empty {
  padding: 1rem 0.75rem;
  border: 1px dashed #d9d2c8;
  border-radius: 8px;
  color: #6b7280;
  background: #f8f5ef;
  font-size: 0.84rem;
  text-align: center;
}

.timeline-group {
  position: relative;
  display: grid;
  gap: 0.35rem;
  padding-bottom: 0.65rem;
}

.timeline-group h3 {
  position: sticky;
  top: 0;
  z-index: 1;
  margin: 0;
  padding: 0.25rem 0 0.2rem;
  background: #fffdf8;
  color: #6b7280;
  font-size: 0.74rem;
  font-weight: 800;
}

.timeline-item {
  position: relative;
  width: 100%;
  display: grid;
  grid-template-columns: 0.75rem minmax(0, 1fr);
  gap: 0.55rem;
  min-height: 3.35rem;
  padding: 0.55rem 0.58rem;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.timeline-item::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: -0.4rem;
  left: 0.93rem;
  width: 1px;
  background: #e5e0d8;
}

.timeline-item:last-child::before {
  bottom: 1.45rem;
}

.timeline-item:hover,
.timeline-item.active {
  border-color: #bfdbfe;
  background: #eff6ff;
}

.timeline-marker {
  position: relative;
  z-index: 1;
  align-self: start;
  width: 0.55rem;
  height: 0.55rem;
  margin-top: 0.32rem;
  border: 2px solid #fffdf8;
  border-radius: 999px;
  background: #64748b;
  box-shadow: 0 0 0 1px #e5e0d8;
}

.timeline-item[data-tone='plan'] .timeline-marker {
  background: #185fa5;
}

.timeline-item[data-tone='test'] .timeline-marker {
  background: #d85a30;
}

.timeline-item[data-tone='reading'] .timeline-marker {
  background: #1d9e75;
}

.timeline-item[data-tone='review'] .timeline-marker {
  background: #534ab7;
}

.timeline-item[data-tone='wrong'] .timeline-marker {
  background: #639922;
}

.timeline-copy {
  display: grid;
  gap: 0.2rem;
  min-width: 0;
}

.timeline-row {
  display: flex;
  justify-content: space-between;
  gap: 0.45rem;
  min-width: 0;
}

.timeline-row strong {
  min-width: 0;
  color: #111827;
  font-size: 0.84rem;
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.timeline-row time {
  flex: 0 0 auto;
  color: #6b7280;
  font-size: 0.72rem;
}

.timeline-meta {
  display: grid;
  gap: 0.12rem;
  color: #6b7280;
  font-size: 0.74rem;
  line-height: 1.35;
}

.timeline-meta span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 960px) {
  .agent-timeline-sidebar {
    grid-template-rows: auto auto auto auto;
  }

  .timeline-list {
    max-height: 18rem;
  }
}
</style>
