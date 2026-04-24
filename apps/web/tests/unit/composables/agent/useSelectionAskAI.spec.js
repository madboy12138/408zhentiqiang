import { describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

import {
  buildSnippetQuestionPayload,
  truncateSnippetText,
  useSelectionAskAI
} from '../../../../src/composables/agent/useSelectionAskAI.js'

describe('useSelectionAskAI', () => {
  it('builds a truncated snippet payload', () => {
    const payload = buildSnippetQuestionPayload({
      card: { card_id: 'card-1', card_type: 'question_card' },
      threadId: 'thread-1',
      selectionText: '  A   B  ',
      surroundingText: 'x'.repeat(2600),
      question: '解释'
    })

    expect(payload).toMatchObject({
      thread_id: 'thread-1',
      card_id: 'card-1',
      card_type: 'question_card',
      selection_text: 'A B',
      question: '解释'
    })
    expect(payload.surrounding_text).toHaveLength(2400)
    expect(truncateSnippetText('a'.repeat(1300), 1200)).toHaveLength(1200)
  })

  it('shows answers returned by the snippet request', async () => {
    const request = vi.fn().mockResolvedValue({ answer_md: '单链表只能顺序访问。' })
    const askAI = useSelectionAskAI({
      enabled: ref(true),
      card: ref({ card_id: 'card-1', card_type: 'question_card' }),
      request
    })

    askAI.selectionText.value = '单链表'
    askAI.surroundingText.value = '单链表题干'
    await askAI.ask()

    expect(request).toHaveBeenCalledWith(expect.objectContaining({
      card_id: 'card-1',
      card_type: 'question_card',
      selection_text: '单链表'
    }))
    expect(askAI.answerMd.value).toBe('单链表只能顺序访问。')
    expect(askAI.errorText.value).toBe('')
  })

  it('keeps the popover open and exposes retry on request failure', async () => {
    const request = vi
      .fn()
      .mockRejectedValueOnce(new Error('LLM timeout'))
      .mockResolvedValueOnce({ answer_md: '重试成功' })
    const askAI = useSelectionAskAI({
      enabled: ref(true),
      card: ref({ card_id: 'card-1', card_type: 'question_card' }),
      request
    })

    askAI.visible.value = true
    askAI.selectionText.value = 'B 树'
    askAI.surroundingText.value = 'B 树定义'
    await askAI.ask()

    expect(askAI.errorText.value).toBe('LLM timeout')
    await askAI.retry()
    expect(askAI.answerMd.value).toBe('重试成功')
    expect(askAI.errorText.value).toBe('')
  })
})
