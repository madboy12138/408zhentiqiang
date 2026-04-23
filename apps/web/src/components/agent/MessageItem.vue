<script setup>
import CardPart from './parts/CardPart.vue'
import ChipsPart from './parts/ChipsPart.vue'
import FollowupActionsBar from './parts/FollowupActionsBar.vue'
import MarkdownPart from './parts/MarkdownPart.vue'
import ToolCallPart from './parts/ToolCallPart.vue'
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

const emit = defineEmits(['select-chip', 'close-followup'])
</script>

<template>
  <article class="message-row" :data-role="message.role">
    <div class="message-bubble">
      <p class="message-role">{{ message.role === 'assistant' ? 'Agent' : message.role === 'user' ? '你' : message.role }}</p>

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
          <template v-else>
            <pre
              v-if="message.role === 'user' && block.part.type === 'text'"
              class="user-text"
            >{{ block.part.text }}</pre>
            <MarkdownPart v-else-if="block.part.type === 'text'" :text="block.part.text" />
            <ChipsPart
              v-else-if="block.part.type === 'chips'"
              :part="block.part"
              @select="emit('select-chip', $event)"
            />
            <ToolCallPart v-else-if="block.part.type === 'tool_call'" :part="block.part" />
            <FollowupActionsBar
              v-else-if="block.part.type === 'followup_actions'"
              :actions="block.part.actions"
              :message-text="message.text"
              @close="emit('close-followup')"
            />
            <p v-else-if="block.part.type === 'error'" class="inline-error">
              {{ block.part.message }}
            </p>
          </template>
        </template>
      </template>
      <template v-else-if="message.role !== 'system'">
        <pre v-if="message.role === 'user'" class="user-text">{{ message.text || '...' }}</pre>
        <MarkdownPart v-else :text="message.text || '...'" />
      </template>

      <span v-if="message.role === 'assistant' && message.status === 'streaming'" class="typing-dot">回复中...</span>
      <span v-else-if="message.role === 'assistant' && message.status === 'cancelling'" class="typing-dot">正在停止...</span>
      <span v-else-if="message.role === 'assistant' && message.status === 'cancelled'" class="cancelled-tag">已停止</span>
    </div>
  </article>
</template>

<style scoped>
.message-row {
  display: flex;
  transition: background-color 0.2s ease, box-shadow 0.2s ease;
}

.message-row[data-role='user'] {
  justify-content: flex-end;
}

.message-row[data-role='assistant'],
.message-row[data-role='system'] {
  justify-content: flex-start;
}

.message-row.flashing {
  border-radius: 12px;
  animation: message-row-highlight 2s ease;
}

@keyframes message-row-highlight {
  0% {
    box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.22);
    background: rgba(234, 242, 254, 0.9);
  }

  55% {
    box-shadow: 0 0 0 5px rgba(37, 99, 235, 0.08);
    background: rgba(234, 242, 254, 0.55);
  }

  100% {
    box-shadow: none;
    background: transparent;
  }
}

.message-bubble {
  display: grid;
  gap: 0.55rem;
  width: min(760px, 92%);
  padding: 0.8rem 0.9rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: #ffffff;
}

.message-row[data-role='user'] .message-bubble {
  width: fit-content;
  max-width: min(520px, 78%);
  background: #eff6ff;
  border-color: rgba(37, 99, 235, 0.16);
  border-radius: 14px 14px 4px 14px;
}

.message-row[data-role='user'] .message-role {
  display: none;
}

.message-role {
  margin: 0;
  color: #64748b;
  font-size: 0.74rem;
  font-weight: 800;
  text-transform: uppercase;
}

.user-text {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  color: #0f172a;
  font-family: inherit;
  font-size: 0.93rem;
  line-height: 1.6;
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

.typing-dot {
  color: #64748b;
  font-size: 0.82rem;
}

.cancelled-tag {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  padding: 0 0.55rem;
  min-height: 1.55rem;
  border-radius: 999px;
  background: #f1f5f9;
  color: #475569;
  font-size: 0.78rem;
  font-weight: 700;
}

.inline-error {
  margin: 0;
  padding: 0.72rem 0.78rem;
  border-radius: 8px;
  background: #fef2f2;
  color: #991b1b;
  font-size: 0.86rem;
}

@media (max-width: 720px) {
  .message-bubble {
    width: 100%;
  }

  .message-row[data-role='user'] .message-bubble {
    max-width: 86%;
  }
}
</style>
