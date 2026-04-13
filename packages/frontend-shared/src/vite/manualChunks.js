export function vendorManualChunks(id = '') {
  const normalizedId = String(id).replaceAll('\\', '/')
  if (!normalizedId.includes('/node_modules/')) return undefined

  if (normalizedId.includes('/node_modules/vue') || normalizedId.includes('/node_modules/@vue/')) {
    return 'vendor-vue'
  }

  if (
    normalizedId.includes('/node_modules/markdown-it') ||
    normalizedId.includes('/node_modules/markdown-it-texmath')
  ) {
    return 'vendor-markdown'
  }

  if (normalizedId.includes('/node_modules/katex')) {
    return 'vendor-katex'
  }

  if (normalizedId.includes('/node_modules/dompurify')) {
    return 'vendor-sanitize'
  }

  return 'vendor-misc'
}
