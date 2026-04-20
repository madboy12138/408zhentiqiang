import { describe, expect, it } from 'vitest'
import { applyAnnotationsToHtml } from '../../../src/notes/applyAnnotationsToHtml'

describe('applyAnnotationsToHtml', () => {
  it('空 annotations 时原样返回 html', () => {
    expect(applyAnnotationsToHtml('<p>hello</p>', [])).toBe('<p>hello</p>')
  })

  it('根据 quote 锚点在正文中插入 <mark> 包裹', () => {
    const html = '<p>进程是资源分配的基本单位。</p>'
    const result = applyAnnotationsToHtml(html, [
      {
        id: 'a1',
        color: 'yellow',
        range: { startOffset: 0, endOffset: 2, quote: '进程是资源分配' },
        comment: ''
      }
    ])
    expect(result).toContain('<mark class="note-annotation"')
    expect(result).toContain('进程是资源分配')
  })

  it('quote 不在原文中时保持 html 不变', () => {
    const html = '<p>正文内容</p>'
    const result = applyAnnotationsToHtml(html, [
      {
        id: 'a2',
        color: 'blue',
        range: { startOffset: 0, endOffset: 3, quote: '不存在' },
        comment: ''
      }
    ])
    expect(result).toBe(html)
  })
})
