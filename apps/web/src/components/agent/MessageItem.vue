<script setup>
import CardPart from './parts/CardPart.vue'
import TextPart from './parts/TextPart.vue'

defineProps({
  message: {
    type: Object,
    required: true
  },
  submitCardAction: {
    type: Function,
    default: null
  },
  startPracticeTask: {
    type: Function,
    default: null
  },
  startReviewTask: {
    type: Function,
    default: null
  }
})
</script>

<template>
  <div class="message-item" :data-role="message.role">
    <div class="message-meta">
      <span>{{ message.role === 'assistant' ? 'Agent' : message.role }}</span>
      <span>{{ message.status }}</span>
    </div>

    <div class="message-parts">
      <template v-if="message.parts?.length">
        <template v-for="(part, index) in message.parts" :key="part.card_id || `${part.type}-${index}`">
          <TextPart v-if="part.type === 'text'" :part="part" />
          <CardPart
            v-else-if="part.type === 'card'"
            :part="part"
            :submit-action="submitCardAction"
            :start-practice-task="startPracticeTask"
            :start-review-task="startReviewTask"
          />
        </template>
      </template>
      <TextPart v-else :part="{ type: 'text', text: message.text || '...' }" />
    </div>
  </div>
</template>

<style scoped>
.message-item {
  display: grid;
  gap: 0.45rem;
}

.message-meta {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  font-size: 0.76rem;
  color: #64748b;
  text-transform: uppercase;
  font-weight: 700;
}

.message-parts {
  display: grid;
  gap: 0.75rem;
}

.message-item[data-role='assistant'] .message-parts {
  color: #0f172a;
}
</style>
