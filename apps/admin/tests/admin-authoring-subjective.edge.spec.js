import { expect, test } from '@playwright/test'
import { BACKEND_BASE_URL } from './helpers/backendRuntime.js'

const ADMIN_ACCOUNT = 'admin'
const ADMIN_PASSWORD = 'admin123456'
const E2E_EXAM_CODE = '408'
const PNG_BUFFER = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a6QAAAAASUVORK5CYII=',
  'base64'
)

function appendQueryToPath(path, query = {}) {
  const url = new URL(path, 'http://admin-e2e.local')
  Object.entries(query).forEach(([key, value]) => {
    if (value == null || String(value).trim() === '') {
      url.searchParams.delete(key)
      return
    }
    url.searchParams.set(key, String(value))
  })
  return `${url.pathname}${url.search}${url.hash}`
}

function buildPublicApiPath(path, extraQuery = {}, examCode = E2E_EXAM_CODE) {
  return appendQueryToPath(path, { examCode, ...extraQuery })
}

function createRunStamp() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
}

async function fetchJson(request, url, options = {}) {
  const response = await request.fetch(url, options)
  expect(response.ok()).toBeTruthy()
  return await response.json()
}

async function loginAdminApi(request) {
  const payload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/admin/auth/login`, {
    method: 'POST',
    data: JSON.stringify({
      account: ADMIN_ACCOUNT,
      password: ADMIN_PASSWORD
    }),
    headers: {
      'Content-Type': 'application/json'
    }
  })

  expect(payload?.accessToken).toBeTruthy()
  return String(payload.accessToken)
}

async function fetchAdminJson(request, accessToken, path, options = {}) {
  return await fetchJson(request, `${BACKEND_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${accessToken}`
    }
  })
}

async function postAdminJson(request, accessToken, path, payload) {
  return await fetchAdminJson(request, accessToken, path, {
    method: 'POST',
    data: JSON.stringify(payload),
    headers: {
      'Content-Type': 'application/json'
    }
  })
}

function buildQuestionPayload({ stamp, questionId, uploadedMarkdown = '', rubricDraft = {}, publishedRubric = {}, subQuestions = [] }) {
  const stemLines = [
    `E2E 主观题题干 ${stamp}`,
    '',
    '请说明一种线性结构的选择，并写出关键边界条件。',
    uploadedMarkdown
  ].filter(Boolean)

  return {
    questionUid: '',
    examCode: E2E_EXAM_CODE,
    year: 2099,
    questionId,
    answerType: 'structured_text',
    questionType: 'comprehensive',
    section: 'ds',
    score: 15,
    title: `E2E 主观题评分依据链路 ${stamp}`,
    pointIds: ['408-DS-1-1'],
    options: [],
    answer: '可使用顺序表或链表，并说明空结构、越界和终止条件。',
    stem: stemLines.join('\n'),
    analysis: '评分时重点关注结构选择的理由，以及是否主动说明边界条件。',
    subQuestions,
    gradingRubric: publishedRubric,
    gradingRubricDraft: rubricDraft,
    overwrite: true
  }
}

function publishRubricFromDraft(draft) {
  return {
    ...draft,
    status: 'published',
    updatedBy: 'admin-e2e',
    updatedAt: ''
  }
}

test.describe.serial('后台主观题录题 Edge 测试', () => {
  test('新建主观题、上传题图、生成并发布评分依据后可作为 Agent 数据底座读取', async ({ request }) => {
    const accessToken = await loginAdminApi(request)
    const stamp = createRunStamp()
    const questionId = 800 + Math.floor(Math.random() * 100)

    const uploadResponse = await request.fetch(`${BACKEND_BASE_URL}/api/v1/admin/authoring/upload-image`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${accessToken}`
      },
      multipart: {
        examCode: E2E_EXAM_CODE,
        year: '2099',
        questionId: String(questionId),
        file: {
          name: `subjective-${stamp}.png`,
          mimeType: 'image/png',
          buffer: PNG_BUFFER
        }
      }
    })
    expect(uploadResponse.ok()).toBeTruthy()
    const uploadPayload = await uploadResponse.json()
    expect(String(uploadPayload?.markdown || '')).toContain(`/question-assets/${E2E_EXAM_CODE}/2099/`)

    const basePayload = buildQuestionPayload({
      stamp,
      questionId,
      uploadedMarkdown: uploadPayload.markdown
    })
    const generated = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/generate-grading-rubric', {
      examCode: basePayload.examCode,
      title: basePayload.title,
      answerType: basePayload.answerType,
      questionType: basePayload.questionType,
      section: basePayload.section,
      score: basePayload.score,
      answer: basePayload.answer,
      stem: basePayload.stem,
      analysis: basePayload.analysis,
      subQuestions: []
    })
    expect(generated?.message).toContain('评分依据草稿已生成')
    expect(generated?.gradingRubricDraft?.subQuestions?.length || 0).toBeGreaterThan(0)

    const payload = buildQuestionPayload({
      stamp,
      questionId,
      uploadedMarkdown: uploadPayload.markdown,
      rubricDraft: generated.gradingRubricDraft,
      publishedRubric: publishRubricFromDraft(generated.gradingRubricDraft),
      subQuestions: generated.subQuestions
    })

    const preview = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/preview', payload)
    expect(preview?.question?.title).toBe(payload.title)
    expect(preview?.question?.stem).toContain(uploadPayload.markdown)
    expect(preview?.question?.gradingRubric?.subQuestions?.length || 0).toBeGreaterThan(0)

    const saved = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/save-markdown', payload)
    expect(saved?.message).toContain('源文件已保存')
    expect(saved?.markdown).toContain(uploadPayload.markdown)

    const published = await postAdminJson(request, accessToken, '/api/v1/admin/authoring/publish', payload)
    expect(published?.message).toContain('题目已保存并发布')
    expect(published?.question?.questionUid).toBeTruthy()
    expect(published?.question?.gradingRubric?.status).toBe('published')
    expect(published?.question?.gradingRubricDraft?.status).toBe('draft')

    const reloaded = await fetchAdminJson(
      request,
      accessToken,
      `/api/v1/admin/authoring/${encodeURIComponent(published.question.questionUid)}`
    )
    expect(reloaded?.question?.title).toBe(payload.title)
    expect(reloaded?.question?.stem).toContain(`/question-assets/${E2E_EXAM_CODE}/2099/`)
    expect(reloaded?.question?.gradingRubric?.subQuestions?.length || 0).toBeGreaterThan(0)

    const publicQuestions = await fetchJson(
      request,
      `${BACKEND_BASE_URL}${buildPublicApiPath('/api/v1/questions', { year: 2099, limit: 1000 })}`
    )
    const publicItem = Array.isArray(publicQuestions?.items)
      ? publicQuestions.items.find((item) => item.questionUid === published.question.questionUid)
      : null
    expect(publicItem?.title).toBe(payload.title)
    expect(publicItem?.questionType).toBe('comprehensive')
    expect(publicItem?.answerType).toBe('structured_text')
    expect(publicItem?.gradingRubric?.status).toBe('published')
  })
})
