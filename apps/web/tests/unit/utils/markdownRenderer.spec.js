import { describe, expect, it } from 'vitest'
import { renderMarkdown } from '../../../src/utils/markdownRenderer.js'

describe('web markdownRenderer', () => {
  it('does not force line breaks for a single newline inside a paragraph', () => {
    const html = renderMarkdown('第一行\n第二行')

    expect(html).not.toContain('<br')
    expect(html).toContain('<p>第一行\n第二行</p>')
  })

  it('keeps blank-line paragraph separation', () => {
    const html = renderMarkdown('第一段\n\n第二段')

    expect(html).toContain('<p>第一段</p>')
    expect(html).toContain('<p>第二段</p>')
  })
})
