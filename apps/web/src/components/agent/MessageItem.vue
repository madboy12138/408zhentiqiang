<script setup>
import CardPart from './parts/CardPart.vue'
import TextPart from './parts/TextPart.vue'
import { groupMessageParts } from './messageBlocks'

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
        <template
          v-for="(block, blockIndex) in groupMessageParts(message.parts)"
          :key="`block-${blockIndex}`"
        >
          <div
            v-if="block.type === 'cards'"
            class="message-cards-grid"
            :data-count="block.items.length"
          >
            <CardPart
              v-for="card in block.items"
              :key="card.card_id || card.id"
              :part="card"
              :submit-action="submitCardAction"
              :start-practice-task="startPracticeTask"
              :start-review-task="startReviewTask"
            />
          </div>
          <TextPart v-else-if="block.part.type === 'text'" :part="block.part" />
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

.message-cards-grid {
  display: grid;
  gap: 0.6rem;
  min-width: 0;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
}

.message-cards-grid[data-count='1'] {
  grid-template-columns: minmax(0, min(60%, 320px));
}
</style>
