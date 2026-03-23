function normalizeLineEndings(text = '') {
  return String(text).replaceAll('\r\n', '\n')
}

function quoteYamlText(value = '') {
  return `"${String(value).replaceAll('\\', '\\\\').replaceAll('"', '\\"')}"`
}

function buildYamlTextLine(key, value, indent = '') {
  const text = normalizeLineEndings(value)
  if (text.includes('\n')) {
    const body = text
      .split('\n')
      .map((line) => `${indent}  ${line}`)
      .join('\n')
    return `${indent}${key}: |\n${body}`
  }
  return `${indent}${key}: ${quoteYamlText(text)}`
}

function normalizePointIds(rawValue) {
  return String(rawValue || '')
    .split(/[\s,，;；]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function normalizeOptions(rawOptions) {
  if (!Array.isArray(rawOptions)) {
    throw new Error('options 必须是数组')
  }

  const seenKeys = new Set()
  const normalized = []

  rawOptions.forEach((item, index) => {
    const key = String(item?.key || '').trim().toUpperCase()
    const text = normalizeLineEndings(item?.text || '').trim()
    if (!key && !text) return
    if (!key || !text) {
      throw new Error(`options[${index}] 必须同时包含 key 和 text`)
    }
    if (seenKeys.has(key)) {
      throw new Error(`options[${index}] 的 key 重复：${key}`)
    }
    seenKeys.add(key)
    normalized.push({ key, text })
  })

  return normalized
}

function normalizeSubQuestions(rawSubQuestions) {
  if (!Array.isArray(rawSubQuestions)) {
    throw new Error('subQuestions 必须是数组')
  }

  return rawSubQuestions
    .map((item, index) => ({
      id: Number(item?.id || index + 1),
      stem: String(item?.stem || '').trim()
    }))
    .filter((item) => item.stem)
}

export function validateDraftLocally(payload) {
  const questionId = Number(payload?.questionId || 0)
  const year = Number(payload?.year || 0)
  const type = String(payload?.type || '').trim()
  const subject = String(payload?.subject || '').trim()
  const title = String(payload?.title || '').trim()
  const stem = normalizeLineEndings(payload?.stem || '').trim()
  const analysis = normalizeLineEndings(payload?.analysis || '').trim()
  const pointIds = Array.isArray(payload?.pointIds) ? payload.pointIds.map((item) => String(item).trim()).filter(Boolean) : normalizePointIds(payload?.pointIds)

  if (!Number.isInteger(questionId) || questionId <= 0) {
    throw new Error('题号必须是正整数')
  }
  if (!Number.isInteger(year) || year <= 0) {
    throw new Error('年份必须是合法的四位数')
  }
  if (!['choice', 'subjective'].includes(type)) {
    throw new Error('题型必须是 choice 或 subjective')
  }
  if (!['ds', 'co', 'os', 'cn'].includes(subject)) {
    throw new Error('学科必须是数据结构、组成原理、操作系统或计算机网络')
  }
  if (!title) {
    throw new Error('标题不能为空')
  }
  if (!pointIds.length) {
    throw new Error('至少填写一个知识点编号')
  }
  if (!stem) {
    throw new Error('题干不能为空')
  }

  if (type === 'choice') {
    const options = normalizeOptions(payload?.options || [])
    const answer = String(payload?.answer || '').trim().toUpperCase()
    if (options.length < 2) {
      throw new Error('选择题至少需要 2 个有效选项')
    }
    const optionKeys = new Set(options.map((item) => item.key))
    if (!optionKeys.has(answer)) {
      throw new Error('正确答案必须命中当前选项 key')
    }
    return {
      year,
      questionId,
      type,
      subject,
      title,
      pointIds,
      options,
      answer,
      stem,
      analysis,
      subQuestions: []
    }
  }

  return {
    year,
    questionId,
    type,
    subject,
    title,
    pointIds,
    options: [],
    answer: '',
    stem,
    analysis,
    subQuestions: normalizeSubQuestions(payload?.subQuestions || [])
  }
}

export function buildMarkdownPreview(question) {
  const lines = [
    '---',
    `id: ${question.questionId}`,
    `year: ${question.year}`,
    `type: ${question.type}`,
    `subject: ${question.subject}`,
    `title: ${quoteYamlText(question.title)}`,
    'pointIds:'
  ]

  question.pointIds.forEach((pointId) => {
    lines.push(`  - ${pointId}`)
  })

  if (question.type === 'choice') {
    lines.push('options:')
    question.options.forEach((option) => {
      lines.push(`  - key: ${option.key}`)
      lines.push(buildYamlTextLine('text', option.text, '    '))
    })
    lines.push(`answer: ${question.answer}`)
  } else if (question.subQuestions.length > 0) {
    lines.push('subQuestions:')
    question.subQuestions.forEach((item) => {
      lines.push(`  - id: ${item.id}`)
      lines.push(buildYamlTextLine('stem', item.stem, '    '))
    })
  }

  lines.push('---', '', '## 题干', '', question.stem, '', '## 解析', '', question.analysis || '')
  return `${lines.join('\n').trim()}\n`
}

export function buildLocalPreviewResponse(payload) {
  const question = validateDraftLocally(payload)
  return {
    message: '暂时无法连接完整预览，已切换为快速预览。保存或发布前请确认管理服务已启动。',
    question,
    markdown: buildMarkdownPreview(question),
    targetPath: `content/questions/${question.year}/${question.questionId}.md`,
    previewMode: 'local'
  }
}
