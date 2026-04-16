import { ref } from 'vue'

function escapeHtml(value = '') {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
}

function renderFallbackMarkdown(content = '') {
  const normalized = String(content || '').replaceAll('\r\n', '\n').trim()
  if (!normalized) return ''

  return normalized
    .split(/\n{2,}/)
    .map((block) => `<p>${escapeHtml(block)}</p>`)
    .join('')
}

export function createMarkdownRuntime({ loadKatexStyle, loadRenderer } = {}) {
  let markdownRendererPromise = null
  let katexStylePromise = null

  const renderMarkdownRef = ref((content = '') => {
    const source = typeof content === 'string' ? content : ''
    return renderFallbackMarkdown(source)
  })

  function renderMarkdown(content = '') {
    return renderMarkdownRef.value(content)
  }

  async function ensureMarkdownRuntime() {
    if (!katexStylePromise && typeof loadKatexStyle === 'function') {
      katexStylePromise = loadKatexStyle().catch(() => {
        katexStylePromise = null
      })
    }

    if (markdownRendererPromise) return markdownRendererPromise

    const rendererPromise = typeof loadRenderer === 'function' ? loadRenderer() : Promise.resolve({})
    markdownRendererPromise = Promise.all([katexStylePromise, rendererPromise])
      .then(([, mod]) => {
        if (typeof mod.renderMarkdown === 'function') {
          renderMarkdownRef.value = mod.renderMarkdown
        }
      })
      .catch(() => {
        markdownRendererPromise = null
      })

    return markdownRendererPromise
  }

  return {
    renderMarkdown,
    ensureMarkdownRuntime
  }
}
