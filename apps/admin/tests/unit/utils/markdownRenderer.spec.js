import { afterEach, describe, expect, it, vi } from 'vitest'

async function loadRendererModule() {
  vi.resetModules()
  return await import('../../../src/utils/markdownRenderer.js')
}

function extractImageSrc(html) {
  const container = document.createElement('div')
  container.innerHTML = html
  return container.querySelector('img')?.getAttribute('src') || ''
}

describe('markdownRenderer', () => {
  afterEach(() => {
    vi.unstubAllEnvs()
  })

  it('resolves question asset URLs against the default admin api origin', async () => {
    vi.stubEnv('VITE_API_BASE_URL', '')
    const { renderMarkdown } = await loadRendererModule()

    const html = renderMarkdown('![题图](/question-assets/2026/1/stem.png)')

    expect(extractImageSrc(html)).toBe('http://127.0.0.1:8000/question-assets/2026/1/stem.png')
  })

  it('uses an explicit api base when one is configured', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:9000/')
    const { renderMarkdown } = await loadRendererModule()

    const html = renderMarkdown('![题图](/uploads/stem.png)')

    expect(extractImageSrc(html)).toBe('http://localhost:9000/uploads/stem.png')
  })
})
