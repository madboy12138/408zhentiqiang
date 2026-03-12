import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import DOMPurify from 'dompurify'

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
