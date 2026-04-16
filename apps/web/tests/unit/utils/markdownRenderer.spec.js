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
  it('renders pure math option content with katex instead of raw text', () => {
    const html = renderMarkdown('$\\frac{1}{14}$')
    const container = document.createElement('div')
    container.innerHTML = html

    expect(container.querySelector('.katex')).not.toBeNull()
    expect(html).not.toContain('$')
    expect(container.textContent).toContain('1')
    expect(container.textContent).toContain('14')
  })
})
