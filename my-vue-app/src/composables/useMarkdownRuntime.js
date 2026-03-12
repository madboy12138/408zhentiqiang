/**
 * useMarkdownRuntime
 * 懒加载 Markdown/KaTeX 渲染运行时，并提供安全降级渲染函数。
 */
import { ref } from 'vue'

export function useMarkdownRuntime() {
  let markdownRendererPromise = null
  let katexStylePromise = null

  function escapeHtml(value = '') {
    return String(value)
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;')
  }

  const renderMarkdownRef = ref((content = '') => {
    const source = typeof content === 'string' ? content : ''
    return escapeHtml(source).replaceAll('\n', '<br />')
  })

  function renderMarkdown(content = '') {
    return renderMarkdownRef.value(content)
  }

  async function ensureMarkdownRuntime() {
    if (!katexStylePromise) {
      katexStylePromise = import('katex/dist/katex.min.css').catch(() => {
        katexStylePromise = null
      })
    }

    if (markdownRendererPromise) return markdownRendererPromise

    markdownRendererPromise = Promise.all([katexStylePromise, import('../utils/markdownRenderer')])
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
