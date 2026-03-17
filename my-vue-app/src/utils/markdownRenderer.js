import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import DOMPurify from 'dompurify'

const API_BASE_URL = String(import.meta.env.VITE_API_BASE_URL || '')
  .trim()
  .replace(/\/+$/, '')

const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: true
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

  if (/^(?:[a-z][a-z\d+.-]*:)?\/\//i.test(url) || /^(?:data|blob|mailto|tel):/i.test(url)) {
    return url
  }

  if ((url.startsWith('/question-assets/') || url.startsWith('/uploads/')) && API_BASE_URL) {
    return `${API_BASE_URL}${url}`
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
  const tableHtml = defaultTableOpenRenderer(tokens, idx, options, env, self)
  return `<div class="markdown-table-wrap">${tableHtml.replace('<table', '<table class="markdown-table"')}`
}

md.renderer.rules.table_close = (tokens, idx, options, env, self) => {
  const tableHtml = defaultTableCloseRenderer(tokens, idx, options, env, self)
  return `${tableHtml}</div>`
}

function sanitize(html) {
  return DOMPurify.sanitize(html, {
    USE_PROFILES: {
      html: true,
      svg: true,
      mathMl: true
    }
  })
}

export function renderMarkdown(content = '') {
  const source = typeof content === 'string' ? content : ''
  const rendered = md.render(source)
  return sanitize(rendered)
}
