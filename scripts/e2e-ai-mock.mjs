#!/usr/bin/env node
import http from 'node:http'
import process from 'node:process'

const DEFAULT_HOST = '127.0.0.1'
const DEFAULT_PORT = 0
const JSON_HEADERS = {
  'Content-Type': 'application/json; charset=utf-8'
}
const failOnceMarkers = new Set()

function readArg(name, fallback = '') {
  const index = process.argv.indexOf(`--${name}`)
  if (index >= 0 && process.argv[index + 1]) {
    return process.argv[index + 1]
  }
  return fallback
}

function sendJson(response, status, payload) {
  response.writeHead(status, JSON_HEADERS)
  response.end(JSON.stringify(payload))
}

async function readJsonBody(request) {
  const chunks = []
  for await (const chunk of request) {
    chunks.push(chunk)
  }

  const raw = Buffer.concat(chunks).toString('utf8')
  if (!raw.trim()) return {}
  return JSON.parse(raw)
}

function collectMessageText(value) {
  if (typeof value === 'string') return value
  if (Array.isArray(value)) {
    return value.map((item) => {
      if (typeof item === 'string') return item
      if (item?.type === 'text') return String(item.text || '')
      if (item?.type === 'image_url') return '[image_url]'
      return collectMessageText(item)
    }).join('\n')
  }
  if (value && typeof value === 'object') {
    return Object.values(value).map(collectMessageText).join('\n')
  }
  return ''
}

function getPromptText(payload) {
  const messages = Array.isArray(payload?.messages) ? payload.messages : []
  return messages.map((message) => collectMessageText(message?.content)).join('\n')
}

function hasImagePart(payload) {
  const messages = Array.isArray(payload?.messages) ? payload.messages : []
  return messages.some((message) => collectMessageText(message?.content).includes('[image_url]'))
}

function openAiResponse(content) {
  return {
    id: `chatcmpl-e2e-${Date.now()}`,
    object: 'chat.completion',
    created: Math.floor(Date.now() / 1000),
    model: 'e2e-ai-mock',
    choices: [
      {
        index: 0,
        finish_reason: 'stop',
        message: {
          role: 'assistant',
          content: JSON.stringify(content)
        }
      }
    ],
    usage: {
      prompt_tokens: 1,
      completion_tokens: 1,
      total_tokens: 2
    }
  }
}

function buildOcrResult() {
  return {
    transcribed_text: '(1) E2E OCR 转写文本：使用顺序表保存关键路径状态。\n(2) 需要补充边界条件，但核心过程可辨认。',
    ocr_warnings: ['E2E mock：局部字迹轻微模糊'],
    confidence_note: 'E2E mock：整体可读'
  }
}

function buildRubricResult() {
  return {
    subQuestions: [
      {
        id: 1,
        stem: '说明数据结构选择与关键边界条件。'
      }
    ],
    gradingRubricDraft: {
      version: 'v1',
      status: 'draft',
      updatedBy: 'ai',
      updatedAt: '',
      totalScore: 10,
      subQuestions: [
        {
          label: '(1)',
          prompt: '说明数据结构选择与关键边界条件。',
          questionType: 'reasoning',
          maxScore: 10,
          sourceQuestionLabels: ['(1)'],
          sourceQuestionIndexes: [1],
          requires: [],
          blocking: false,
          partialPolicy: 'allow_partial',
          resultAnswer: '',
          resultAliases: [],
          resultGradingNotes: '',
          scoringPoints: [
            {
              title: '结构选择',
              maxScore: 5,
              description: '能够说明选择的数据结构及其作用。',
              acceptableAliases: ['顺序表', '数组', '链表'],
              deductionNotes: '只给出名称但没有说明作用时酌情扣分。',
              strictness: 'normal',
              requires: [],
              blocking: false,
              partialPolicy: 'allow_partial'
            },
            {
              title: '边界条件',
              maxScore: 5,
              description: '能够说明空集、越界或终止条件等关键边界。',
              acceptableAliases: ['边界', '终止条件', '越界'],
              deductionNotes: '遗漏边界条件时不给满分。',
              strictness: 'normal',
              requires: [],
              blocking: false,
              partialPolicy: 'allow_partial'
            }
          ]
        }
      ]
    },
    reviewWarnings: ['E2E mock：评分依据草稿需要人工确认后发布。']
  }
}

function buildGradingResult() {
  return {
    totalScore: 10,
    overallFeedback: 'E2E mock：作答覆盖了主要采分点。',
    strengths: ['结构选择表述清楚', '边界条件有所提及'],
    missingPoints: [],
    subQuestionResults: [
      {
        label: '(1)',
        prompt: '说明数据结构选择与关键边界条件。',
        questionType: 'reasoning',
        awardedScore: 10,
        summary: 'E2E mock：结构选择与边界条件均命中。',
        sourceQuestionLabels: ['(1)'],
        sourceQuestionIndexes: [1],
        requires: [],
        blocking: false,
        partialPolicy: 'allow_partial',
        evidenceQuote: 'E2E OCR 转写文本',
        missingPoints: [],
        resultEvaluation: {
          matched: false,
          matchedAnswer: '',
          reason: ''
        },
        scoringPointResults: [
          {
            title: '结构选择',
            awardedScore: 5,
            reason: 'E2E mock：命中结构选择。',
            evidenceQuote: '使用顺序表保存关键路径状态',
            requires: [],
            blocking: false,
            partialPolicy: 'allow_partial'
          },
          {
            title: '边界条件',
            awardedScore: 5,
            reason: 'E2E mock：命中边界条件。',
            evidenceQuote: '需要补充边界条件',
            requires: [],
            blocking: false,
            partialPolicy: 'allow_partial'
          }
        ]
      }
    ]
  }
}

function inferResponsePayload(payload) {
  const promptText = getPromptText(payload)
  if (hasImagePart(payload)) {
    const failOnceMarker = promptText.match(/E2E_OCR_RETRY_ONCE(?:_[A-Za-z0-9-]+)?/)?.[0] || ''
    if (failOnceMarker && !failOnceMarkers.has(failOnceMarker)) {
      failOnceMarkers.add(failOnceMarker)
      return {
        status: 503,
        payload: {
          error: {
            message: 'E2E mock OCR 首次识别失败'
          }
        }
      }
    }
    return { status: 200, payload: openAiResponse(buildOcrResult()) }
  }

  if (promptText.includes('阅卷规则设计专家') || promptText.includes('评分依据草稿')) {
    return { status: 200, payload: openAiResponse(buildRubricResult()) }
  }

  return { status: 200, payload: openAiResponse(buildGradingResult()) }
}

const host = readArg('host', process.env.HOST || DEFAULT_HOST)
const port = Number(readArg('port', process.env.PORT || String(DEFAULT_PORT)))

const server = http.createServer(async (request, response) => {
  const requestUrl = new URL(request.url || '/', `http://${host}:${port || 80}`)

  if (request.method === 'GET' && requestUrl.pathname === '/health') {
    sendJson(response, 200, { ok: true })
    return
  }

  if (request.method !== 'POST' || !requestUrl.pathname.endsWith('/chat/completions')) {
    sendJson(response, 404, { error: { message: 'Not found' } })
    return
  }

  try {
    const payload = await readJsonBody(request)
    const result = inferResponsePayload(payload)
    sendJson(response, result.status, result.payload)
  } catch (error) {
    sendJson(response, 400, {
      error: {
        message: `Invalid request: ${error?.message || 'unknown error'}`
      }
    })
  }
})

server.listen(port, host, () => {
  const address = server.address()
  const resolvedPort = typeof address === 'object' && address ? address.port : port
  console.log(`[e2e-ai-mock] listening on http://${host}:${resolvedPort}`)
})

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    server.close(() => process.exit(0))
  })
}
