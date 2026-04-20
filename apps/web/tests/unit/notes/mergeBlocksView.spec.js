import { describe, expect, it } from 'vitest'
import { mergeBlocksView } from '../../../src/notes/mergeBlocksView'

function makeOfficial(blockId, heading, rawMarkdown = `## ${heading}\n\n正文`) {
  return {
    blockId,
    level: 2,
    heading,
    rawMarkdown,
    order: 1,
    hasStableAnchor: true,
    isPreamble: false
  }
}

describe('mergeBlocksView', () => {
  it('官方块无 override 时原样展示', () => {
    const officialBlocks = [makeOfficial('b1', '题目')]
    const { items, hiddenCount } = mergeBlocksView({ officialBlocks, userBlocks: [] })
    expect(items).toHaveLength(1)
    expect(items[0].kind).toBe('official')
    expect(items[0].displayMarkdown).toContain('正文')
    expect(hiddenCount).toBe(0)
  })

  it('fork override 替换官方内容，inserted 块紧随锚点之后，hidden 展示占位', () => {
    const officialBlocks = [
      makeOfficial('b1', 'A'),
      makeOfficial('b2', 'B'),
      makeOfficial('b3', 'C')
    ]
    const userBlocks = [
      {
        id: 'u1',
        kind: 'fork',
        blockId: 'b1',
        displayMode: 'override',
        userOverride: { markdown: '# 我改过的 A', editedAt: 0 },
        createdAt: 1
      },
      {
        id: 'u2',
        kind: 'insert',
        blockId: 'insert-1',
        anchorBlockId: 'b1',
        displayMode: 'override',
        userOverride: { markdown: '## 补充笔记', editedAt: 0 },
        createdAt: 2
      },
      {
        id: 'u3',
        kind: 'hidden',
        blockId: 'b2',
        displayMode: 'raw',
        createdAt: 3
      }
    ]

    const { items, hiddenCount } = mergeBlocksView({ officialBlocks, userBlocks })

    expect(hiddenCount).toBe(1)
    expect(items.map((i) => i.kind)).toEqual([
      'official',
      'inserted',
      'hidden-placeholder',
      'official'
    ])
    expect(items[0].displayMarkdown).toContain('我改过的 A')
    expect(items[1].displayMarkdown).toContain('补充笔记')
    expect(items[2].blockId).toBe('b2')
  })

  it('已软删除的 userBlock 不参与渲染', () => {
    const officialBlocks = [makeOfficial('b1', 'A')]
    const userBlocks = [
      {
        id: 'u1',
        kind: 'fork',
        blockId: 'b1',
        displayMode: 'override',
        userOverride: { markdown: '改了', editedAt: 0 },
        deletedAt: 1,
        createdAt: 1
      }
    ]
    const { items } = mergeBlocksView({ officialBlocks, userBlocks })
    expect(items[0].userBlock).toBeNull()
    expect(items[0].displayMarkdown).toContain('正文')
  })
})
