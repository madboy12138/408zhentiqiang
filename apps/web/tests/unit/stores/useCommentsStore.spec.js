const commentsRepositoryMock = vi.hoisted(() => ({
  createComment: vi.fn(),
  deleteComment: vi.fn(),
  fetchComments: vi.fn(),
  toggleCommentLike: vi.fn()
}))

vi.mock('../../../src/repositories/commentsRepository.js', () => commentsRepositoryMock)

async function loadCommentsStore() {
  vi.resetModules()
  const module = await import('../../../src/stores/useCommentsStore.js')
  return module.useCommentsStore()
}

describe('useCommentsStore', () => {
  beforeEach(() => {
    commentsRepositoryMock.createComment.mockReset()
    commentsRepositoryMock.deleteComment.mockReset()
    commentsRepositoryMock.fetchComments.mockReset()
    commentsRepositoryMock.toggleCommentLike.mockReset()
  })

  it('uses questionUid as the only thread key', async () => {
    const store = await loadCommentsStore()

    expect(store.resolveQuestionKey({ questionUid: 'comments-q-1', questionId: 12 })).toBe('comments-q-1')
    expect(store.resolveQuestionKey({ questionId: 12 })).toBe('')
    expect(store.commentsFor({ questionId: 12 }).value).toEqual([])
  })

  it('rejects loading comments without questionUid', async () => {
    const store = await loadCommentsStore()

    await expect(store.load({ questionId: 12 })).rejects.toThrow('缺少 questionUid')
  })
})
