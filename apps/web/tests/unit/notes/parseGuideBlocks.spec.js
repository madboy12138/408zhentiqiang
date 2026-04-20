import { describe, expect, it } from 'vitest'
import { parseGuideBlocks, hashBlockMarkdown } from '../../../src/notes/parseGuideBlocks'

describe('parseGuideBlocks', () => {
  it('将 block-id 注释与 heading 关联为独立块', () => {
    const markdown = [
      '导读段落，会进入 preamble 块。',
      '',
      '<!-- block-id: abc-001 -->',
      '## 基础概念',
      '',
      '正文 A',
      '',
      '<!-- block-id: abc-002 -->',
      '### 子知识点',
      '',
      '正文 B'
    ].join('\n')

    const blocks = parseGuideBlocks(markdown)
    expect(blocks).toHaveLength(3)
    expect(blocks[0]).toMatchObject({ blockId: '__preamble__', isPreamble: true })
    expect(blocks[1]).toMatchObject({ blockId: 'abc-001', level: 2, hasStableAnchor: true })
    expect(blocks[1].heading).toBe('基础概念')
    expect(blocks[1].rawMarkdown).toContain('正文 A')
    expect(blocks[2]).toMatchObject({ blockId: 'abc-002', level: 3 })
    expect(blocks[2].rawMarkdown).toContain('正文 B')
  })

  it('缺少 block-id 注释时用回退 id 兜底', () => {
    const markdown = ['## 进程与线程', '正文'].join('\n')
    const [block] = parseGuideBlocks(markdown)
    expect(block.hasStableAnchor).toBe(false)
    expect(block.blockId).toMatch(/^fallback-1-/)
  })

  it('无 heading 的纯文本作为唯一 preamble 块返回', () => {
    const markdown = '整段正文，无 heading。'
    const blocks = parseGuideBlocks(markdown)
    expect(blocks).toHaveLength(1)
    expect(blocks[0].isPreamble).toBe(true)
    expect(blocks[0].rawMarkdown).toContain('整段正文')
  })
})

describe('hashBlockMarkdown', () => {
  it('相同内容生成相同 hash，变更后 hash 不同', () => {
    const a = hashBlockMarkdown('## A\n正文')
    const b = hashBlockMarkdown('## A\n正文')
    const c = hashBlockMarkdown('## A\n正文 *')
    expect(a).toBe(b)
    expect(a).not.toBe(c)
  })
})
