import { describe, expect, it } from 'vitest'

import { applyMarkdownToolbarAction } from '../../../src/admin/utils/markdownToolbar.js'

describe('markdownToolbar', () => {
  it('wraps the current selection for inline formatting', () => {
    const result = applyMarkdownToolbarAction('录入题干', { start: 2, end: 4 }, 'bold')

    expect(result).toEqual({
      value: '录入**题干**',
      selectionStart: 4,
      selectionEnd: 6
    })
  })

  it('inserts fenced code blocks with surrounding spacing', () => {
    const result = applyMarkdownToolbarAction('题干开头', { start: 4, end: 4 }, 'codeBlock')

    expect(result.value).toBe('题干开头\n\n```\n代码块\n```')
    expect(result.selectionStart).toBe(10)
    expect(result.selectionEnd).toBe(13)
  })

  it('prefixes selected lines for ordered lists', () => {
    const result = applyMarkdownToolbarAction('步骤一\n步骤二', { start: 0, end: 7 }, 'orderedList')

    expect(result).toEqual({
      value: '1. 步骤一\n2. 步骤二',
      selectionStart: 0,
      selectionEnd: 13
    })
  })
})
