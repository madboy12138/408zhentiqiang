describe('admin router', () => {
  it('resolves /questions to the protected admin-not-found route', async () => {
    const { router } = await import('../../../src/router/index.js')

    const resolved = router.resolve('/questions')

    expect(resolved.name).toBe('admin-not-found')
    expect(resolved.meta.requiresAdminAuth).toBe(true)
  })
})
