import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import DOMPurify from 'dompurify'

export function createMarkdownRenderer({ resolveApiBaseUrl } = {}) {
  const apiBaseUrl = typeof resolveApiBaseUrl === 'function' ? resolveApiBaseUrl() : ''
  const md = new MarkdownIt({
    html: false,
    linkify: true,
    breaks: false
  })

  md.use(texmath, {
    engine: katex,
    delimiters: 'dollars',
    katexOptions: {
      throwOnError: false,
      strict: 'ignore'
    }
  })

  function resolveMarkdownAssetUrl(rawUrl = '') {
    const url = String(rawUrl || '').trim()
    if (!url) return url

    // 外链、data url 和 blob url 保持原样；仅对后端静态资源路径补完整基址。
    if (/^(?:[a-z][a-z\d+.-]*:)?\/\//i.test(url) || /^(?:data|blob|mailto|tel):/i.test(url)) {
      return url
    }

    if ((url.startsWith('/question-assets/') || url.startsWith('/uploads/')) && apiBaseUrl) {
      return `${apiBaseUrl}${url}`
    }

    return url
  }

  const defaultImageRenderer =
    md.renderer.rules.image ||
    ((tokens, idx, options, env, self) => self.renderToken(tokens, idx, options))
  const defaultTableOpenRenderer =
    md.renderer.rules.table_open ||
    ((tokens, idx, options, env, self) => self.renderToken(tokens, idx, options))
  const defaultTableCloseRenderer =
    md.renderer.rules.table_close ||
    ((tokens, idx, options, env, self) => self.renderToken(tokens, idx, options))

  md.renderer.rules.image = (tokens, idx, options, env, self) => {
    const token = tokens[idx]
    const currentSrc = token.attrGet('src')
    const resolvedSrc = resolveMarkdownAssetUrl(currentSrc)
    if (resolvedSrc && resolvedSrc !== currentSrc) {
      token.attrSet('src', resolvedSrc)
    }
    return defaultImageRenderer(tokens, idx, options, env, self)
  }

  md.renderer.rules.table_open = (tokens, idx, options, env, self) => {
    // 表格额外包一层滚动容器，避免真题里的宽表把移动端抽屉撑坏。
    const tableHtml = defaultTableOpenRenderer(tokens, idx, options, env, self)
    return `<div class="markdown-table-wrap">${tableHtml.replace('<table', '<table class="markdown-table"')}`
  }

  md.renderer.rules.table_close = (tokens, idx, options, env, self) => {
    const tableHtml = defaultTableCloseRenderer(tokens, idx, options, env, self)
    return `${tableHtml}</div>`
  }

  function sanitize(html) {
    // Markdown 渲染最终都要走白名单清洗，避免题库内容和评论渲染引入可执行片段。
    return DOMPurify.sanitize(html, {
      USE_PROFILES: {
        html: true,
        svg: true,
        mathMl: true
      }
    })
  }

  return function renderMarkdown(content = '') {
    const source = typeof content === 'string' ? content : ''
    const rendered = md.render(source)
    return sanitize(rendered)
  }
}
