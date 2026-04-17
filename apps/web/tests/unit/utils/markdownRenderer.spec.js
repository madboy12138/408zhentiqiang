import { readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { renderMarkdown } from '../../../src/utils/markdownRenderer.js'

const mathQuestionRoot = path.resolve(process.cwd(), '../../content/questions/396/2023')
const katexRegressionQuestionIds = [5, 6, 11, 12, 15, 18, 19, 27, 28, 29, 30, 31, 32, 34, 35]

function loadStem(questionId) {
  const markdown = readFileSync(path.join(mathQuestionRoot, `${questionId}.md`), 'utf8')
  const match = markdown.match(/## 题干\s*([\s\S]*?)\n## /)
  return match?.[1]?.trim() || ''
}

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

  it('renders 396 2023 math stems with katex after answer placeholders', () => {
    for (const questionId of katexRegressionQuestionIds) {
      const html = renderMarkdown(loadStem(questionId))
      const container = document.createElement('div')
      container.innerHTML = html

      expect(container.querySelector('.katex'), `question ${questionId}`).not.toBeNull()
      expect(html, `question ${questionId}`).not.toContain('$')
      expect(container.textContent, `question ${questionId}`).toContain('（ ）。')
    }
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
