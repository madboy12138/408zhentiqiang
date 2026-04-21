<script setup>
import { computed } from 'vue'

const props = defineProps({
  card: {
    type: Object,
    required: true
  }
})

const payload = computed(() => props.card?.payload || {})
const bubbles = computed(() => Array.isArray(payload.value.bubbles) ? payload.value.bubbles : [])
</script>

<template>
  <article class="greeting-card">
    <header class="card-head">
      <p class="card-kicker">Today</p>
      <h3>{{ payload.title || '今日学习' }}</h3>
      <p>{{ payload.message || '保持节奏，从一个任务开始。' }}</p>
    </header>
    <div class="bubble-list">
      <button v-for="bubble in bubbles" :key="bubble.id" type="button" class="bubble-btn">
        {{ bubble.label }}
      </button>
    </div>
  </article>
</template>

<style scoped>
.greeting-card {
  display: grid;
  gap: 0.85rem;
  padding: 0.95rem;
  border: 1px solid rgba(20, 184, 166, 0.2);
  border-radius: 8px;
  background: #ffffff;
}

.card-kicker {
  margin: 0;
  color: #0f766e;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0;
  text-transform: uppercase;
}

.card-head h3 {
  margin: 0.12rem 0 0;
  color: #0f172a;
  font-size: 1.08rem;
  line-height: 1.35;
}

.card-head p:last-child {
  margin: 0.25rem 0 0;
  color: #475569;
  font-size: 0.88rem;
}

.bubble-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.bubble-btn {
  min-height: 2.2rem;
  padding: 0 0.7rem;
  border: 1px solid rgba(20, 184, 166, 0.2);
  border-radius: 999px;
  background: #f0fdfa;
  color: #0f766e;
  font-size: 0.84rem;
  font-weight: 700;
}
</style>
