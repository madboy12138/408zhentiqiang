import { ref } from 'vue'

function escapeHtml(value = '') {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
}

export function createMarkdownRuntime({ loadKatexStyle, loadRenderer } = {}) {
  let markdownRendererPromise = null
  let katexStylePromise = null

  const renderMarkdownRef = ref((content = '') => {
    const source = typeof content === 'string' ? content : ''
    return escapeHtml(source).replaceAll('\n', '<br />')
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
