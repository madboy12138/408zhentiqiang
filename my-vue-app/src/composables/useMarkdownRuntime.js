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
    // 运行时尚未加载完成前先退化成纯文本换行渲染，避免界面直接闪出原始 undefined。
    return escapeHtml(source).replaceAll('\n', '<br />')
  })

  function renderMarkdown(content = '') {
    return renderMarkdownRef.value(content)
  }

  async function ensureMarkdownRuntime() {
    if (!katexStylePromise) {
      // KaTeX 样式单独懒加载，避免不含公式的首屏也提前背上这部分成本。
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
        // 失败时重置 promise，后续页面仍可再次尝试加载正式渲染器。
        markdownRendererPromise = null
      })

    return markdownRendererPromise
  }

  return {
    renderMarkdown,
    ensureMarkdownRuntime
  }
}
