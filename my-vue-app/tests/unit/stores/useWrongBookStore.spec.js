const wrongBookRepositoryMock = vi.hoisted(() => ({
  addWrongBookItem: vi.fn(),
  fetchWrongBook: vi.fn(),
  removeWrongBookItem: vi.fn()
}))

vi.mock('../../../src/repositories/wrongBookRepository.js', () => wrongBookRepositoryMock)

async function loadWrongBookStore() {
  vi.resetModules()
  const module = await import('../../../src/stores/useWrongBookStore.js')
  return module.useWrongBookStore()
}

const targetQuestion = {
  id: 12,
  year: 2025,
  questionUid: 'wrong-q-12'
}

describe('useWrongBookStore', () => {
  beforeEach(() => {
    wrongBookRepositoryMock.addWrongBookItem.mockReset()
    wrongBookRepositoryMock.fetchWrongBook.mockReset()
    wrongBookRepositoryMock.removeWrongBookItem.mockReset()
  })

  it('adds, toggles and removes wrong-book entries with optimistic state', async () => {
    const store = await loadWrongBookStore()
    wrongBookRepositoryMock.addWrongBookItem.mockResolvedValue(undefined)
    wrongBookRepositoryMock.removeWrongBookItem.mockResolvedValue(undefined)

    const addResult = await store.add(targetQuestion, { count: 2 })
    expect(addResult).toEqual({ ok: true, action: 'added' })
    expect(wrongBookRepositoryMock.addWrongBookItem).toHaveBeenCalledWith({
      questionUid: 'wrong-q-12',
      count: 2
    })
    expect(store.getMeta(targetQuestion)).toMatchObject({
      collected: true,
      count: 2
    })

    const removeResult = await store.toggle(targetQuestion)
    expect(removeResult).toEqual({ ok: true, action: 'removed' })
    expect(wrongBookRepositoryMock.removeWrongBookItem).toHaveBeenCalledWith({
      questionUid: 'wrong-q-12'
    })
    expect(store.getMeta(targetQuestion)).toBeNull()
  })

  it('rolls back optimistic add failures', async () => {
    const store = await loadWrongBookStore()
    wrongBookRepositoryMock.addWrongBookItem.mockRejectedValue(new Error('network down'))

    const result = await store.add(targetQuestion, { count: 1 })

    expect(result.ok).toBe(false)
    expect(store.getMeta(targetQuestion)).toBeNull()
    expect(store.errorText.value).toBe('network down')
  })

  it('rolls back optimistic remove failures', async () => {
    const store = await loadWrongBookStore()
    wrongBookRepositoryMock.addWrongBookItem.mockResolvedValue(undefined)
    wrongBookRepositoryMock.removeWrongBookItem.mockRejectedValue(new Error('remove failed'))

    await store.add(targetQuestion, { count: 3 })
    const result = await store.remove(targetQuestion)

    expect(result.ok).toBe(false)
    expect(store.getMeta(targetQuestion)).toMatchObject({
      collected: true,
      count: 3
    })
    expect(store.errorText.value).toBe('remove failed')
  })
})
