function normalizeToken(value) {
  return String(value ?? '').trim()
}

function unwrapLatexMathDelimiters(value) {
  let text = normalizeToken(value)
  let changed = true

  while (changed) {
    changed = false
    if ((text.startsWith('$$') && text.endsWith('$$')) || (text.startsWith('\\[') && text.endsWith('\\]'))) {
      text = text.startsWith('$$') ? text.slice(2, -2).trim() : text.slice(2, -2).trim()
      changed = true
      continue
    }
    if ((text.startsWith('$') && text.endsWith('$')) || (text.startsWith('\\(') && text.endsWith('\\)'))) {
      text = text.startsWith('$') ? text.slice(1, -1).trim() : text.slice(2, -2).trim()
      changed = true
    }
  }

  return text
}

function normalizeDecimalToken(token) {
  if (!/^[+-]?\d+\.\d+$/.test(token)) return token
  const next = token.replace(/(\.\d*?[1-9])0+$/, '$1').replace(/\.0+$/, '')
  return next === '-0' ? '0' : next
}

function normalizeDecimalLiterals(value) {
  return value.replace(/(?<![A-Za-z\\])[-+]?\d+\.\d+(?![A-Za-z])/g, (match) => normalizeDecimalToken(match))
}

export function normalizeFormulaLatexV1(value) {
  let text = unwrapLatexMathDelimiters(value)
  if (!text) return ''

  text = text
    .replace(/\\left/g, '')
    .replace(/\\right/g, '')
    .replace(/\\dfrac/g, '\\frac')
    .replace(/\\tfrac/g, '\\frac')
    .replace(/\s+/g, '')

  text = normalizeDecimalLiterals(text)
  return text.trim()
}

export function buildBlankAcceptedAnswers(extension = {}) {
  const correctAnswer = normalizeToken(extension?.correctAnswer)
  const aliases = Array.isArray(extension?.acceptedAliases) ? extension.acceptedAliases : []
  const answers = [correctAnswer, ...aliases.map((item) => normalizeToken(item))]
  return answers.filter((item, index) => item && answers.indexOf(item) === index)
}

export function scoreBlankFormulaSubmission(submittedAnswer, extension = {}) {
  const acceptedAnswers = buildBlankAcceptedAnswers(extension)
  const normalizedSubmittedAnswer = normalizeFormulaLatexV1(submittedAnswer)
  const matchedAnswer = acceptedAnswers.find((answer) => normalizeFormulaLatexV1(answer) === normalizedSubmittedAnswer) || ''

  return {
    acceptedAnswers,
    normalizedSubmittedAnswer,
    matchedAnswer,
    matchStatus: !normalizedSubmittedAnswer ? 'unanswered' : matchedAnswer ? 'matched' : 'unmatched',
    isCorrect: Boolean(normalizedSubmittedAnswer && matchedAnswer)
  }
}
