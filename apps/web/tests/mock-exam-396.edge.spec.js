import { expect, test } from '@playwright/test'
import {
  buildBackendUrl,
  buildExamApiPath,
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  fetchJson,
  getAccessToken,
  registerAccount
} from './helpers/userSession'
import { completeSubjectiveGradingInBackend } from './helpers/examSession'

const EXAM_CODE = '396'
const TARGET_YEAR = 2026
const EXAM_TITLE = '396 经综'
const ESSAY_TITLE = '效率与公平需要同向而行'
const ESSAY_ANSWER = [
  `${ESSAY_TITLE}`,
  '效率与公平常被误解为彼此排斥的两种目标，似乎追求效率就一定会牺牲公平，强调公平就难免降低效率。实际上，这种看法过于简单。真正成熟的制度设计，不是把两者摆成非此即彼的选择题，而是通过规则安排、资源配置和责任分担，让效率与公平在同一套体系中相互支撑。',
  '先看效率。效率强调资源使用的结果，要求有限的人力、物力和时间发挥更大的价值。如果没有效率，公共财政会被浪费，组织运行会被拖慢，个人努力也难以转化成真实回报。但如果只有效率而没有公平，短期也许会产生亮眼数字，长期却容易形成机会失衡、程序失信和心理失衡，最后反而损害整体运行质量。人们一旦觉得规则只偏向少数人，就会降低合作意愿，效率也会随之下降。',
  '再看公平。公平不是平均主义，也不是否认差异，而是在承认能力、岗位和贡献差别的基础上，保证起点机会合理、过程规则公开、结果分配有据可循。只有让多数人相信努力能够获得回报、规则不会随意倾斜，社会和组织才会形成稳定预期。稳定预期本身就是效率的前提，因为它能减少试错成本、交易成本和不必要的内耗。',
  '现实中，很多成功经验都说明效率与公平可以协同实现。教育领域如果只追求升学率，可能会把资源过度集中到少数群体，导致长期的人才基础受损；但如果在保障基本教育机会公平的同时，按照真实需求优化教学资源，就能既提升整体质量，也扩大人才储备。企业管理也是如此。透明的晋升规则、清晰的考核标准和合理的激励机制，看似增加了制度建设成本，实际上减少了猜疑和摩擦，让员工把精力放在工作本身，从而提升组织效率。',
  '因此，处理效率与公平关系，关键不在于简单站队，而在于优化制度。第一，要让规则可见，让评价标准公开透明。第二，要让资源配置有反馈机制，能够根据实际效果动态调整。第三，要给弱势群体提供基本保障与必要支持，避免他们因起点差距被永久排除在竞争之外。这样做并不是拖累效率，而是在为更长久、更健康的效率创造条件。',
  '从更长远的角度看，公平是效率可以持续的土壤，效率是公平能够兑现的保障。没有效率，公平容易停留在口号；没有公平，效率容易变成短期冲刺。把两者结合起来，发展才不会失去方向，制度也才能获得真正的生命力。'
].join('\n\n')

function normalizeQuestionType(item) {
  return String(item?.questionType || item?.type || '').trim().toLowerCase()
}

function findWrongOption(question) {
  const correctAnswer = String(question?.answer || '').trim().toUpperCase()
  return Array.isArray(question?.options)
    ? question.options.find((option) => String(option?.key || '').trim().toUpperCase() !== correctAnswer)
    : null
}

function extractSessionId(url) {
  const match = String(url || '').match(/\/mock-exam\/result\/(\d+)/)
  return Number(match?.[1] || 0)
}

async function get396ExamFixtures(request) {
  const payload = await fetchJson(
    request,
    buildBackendUrl('/api/v1/questions', {
      examCode: EXAM_CODE,
      year: TARGET_YEAR,
      limit: 1000
    })
  )
  const items = Array.isArray(payload?.items) ? payload.items : []
  const choiceQuestion = items.find(
    (item) => normalizeQuestionType(item) === 'choice' && Array.isArray(item?.options) && item.options.length >= 2
  )
  const essayQuestion = items.find(
    (item) => String(item?.answerType || '').trim() === 'structured_text'
  )

  expect(choiceQuestion).toBeTruthy()
  expect(essayQuestion).toBeTruthy()

  return {
    choiceQuestion,
    essayQuestion
  }
}

async function waitForSubjectiveGrading(request, token, sessionId) {
  await expect
    .poll(
      async () => {
        const resultPayload = await fetchAuthedJson(
          request,
          token,
          buildExamApiPath(`/api/v1/exams/sessions/${sessionId}/result`, {}, EXAM_CODE)
        )

        return {
          finalScoreReady: Boolean(resultPayload?.session?.finalScoreReady),
          subjectiveGradedCount: Number(resultPayload?.summary?.subjectiveGradedCount || 0),
          subjectivePendingCount:
            Number(resultPayload?.summary?.subjectiveQueuedCount || 0) +
            Number(resultPayload?.summary?.subjectiveProcessingCount || 0)
        }
      },
      {
        timeout: 30_000,
        interval: 500
      }
    )
    .toMatchObject({
      finalScoreReady: true,
      subjectivePendingCount: 0
    })
}

test.describe.serial('Edge 396 模拟真题链路', () => {
  test('396 2026 模考提交后等待判卷完成、复盘并加入错题', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_396_2026_user', '396链路员')
    const { choiceQuestion, essayQuestion } = await get396ExamFixtures(request)
    const wrongOption = findWrongOption(choiceQuestion)
    let token = ''

    expect(wrongOption).toBeTruthy()

    try {
      await page.goto(buildExamPath('/practice', EXAM_CODE))
      await expect(page.locator('.brand-title')).toContainText(EXAM_TITLE)

      await page.getByRole('button', { name: '登录', exact: true }).click()
      await registerAccount(page, credentials)
      await expect(page.locator('.user-pill .user-name')).toHaveText(credentials.nickname)

      token = await getAccessToken(page)
      expect(token).toBeTruthy()

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(TARGET_YEAR) }).first()
      await expect(targetYearNavItem).toBeVisible()
      await targetYearNavItem.click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${TARGET_YEAR}.*exam=${EXAM_CODE}|/mock-exam\\?.*exam=${EXAM_CODE}.*year=${TARGET_YEAR}`))

      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${TARGET_YEAR} 年模考`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()

      await page.getByRole('button', { name: `第 ${choiceQuestion.questionId} 题` }).click()
      await page.getByRole('button', { name: new RegExp(`^${String(wrongOption?.key || '').toUpperCase()}`) }).click()
      await expect(page.locator('.save-status')).toContainText('已自动保存')

      await page.getByRole('button', { name: `第 ${essayQuestion.questionId} 题` }).click()
      await page.locator('.exam-subjective-input').fill(ESSAY_ANSWER)
      await expect(page.locator('.save-status')).toContainText('已自动保存')

      await page.getByRole('button', { name: '交卷' }).click()
      await page.getByRole('button', { name: '确认交卷' }).click()

      await expect(page.locator('.exam-result-view')).toBeVisible()
      await expect(page.getByText(`${TARGET_YEAR} 年真题模考`).first()).toBeVisible()
      await expect(page.getByText('主观题正在批改中')).toBeVisible()

      const sessionId = extractSessionId(page.url())
      expect(sessionId).toBeGreaterThan(0)

      completeSubjectiveGradingInBackend(sessionId)
      await waitForSubjectiveGrading(request, token, sessionId)

      const finalScoreHeading = page.getByText('最终总分')
      if (!(await finalScoreHeading.isVisible().catch(() => false))) {
        await page.reload()
      }

      await expect(finalScoreHeading).toBeVisible()
      await expect(page.getByText('本场模拟结果已完整生成，可继续查看各题表现与复盘内容。')).toBeVisible()
      await expect(
        page.locator('.subjective-archive-card', { hasText: `第 ${essayQuestion.questionId} 题` }).first()
      ).not.toContainText(/等待批改|批改中|结果暂未生成/)

      await page.getByRole('button', { name: '查看全卷解析', exact: true }).click()
      await expect(page.locator('.exam-review-view')).toBeVisible()

      const choiceReviewItem = page.locator('.review-list-item', { hasText: `第 ${choiceQuestion.questionId} 题` }).first()
      const essayReviewItem = page.locator('.review-list-item', { hasText: `第 ${essayQuestion.questionId} 题` }).first()

      await expect(choiceReviewItem).toContainText('错误')
      await choiceReviewItem.click()
      await expect(page.locator('.review-list-item.active')).toContainText(`第 ${choiceQuestion.questionId} 题`)

      await expect(essayReviewItem).toContainText(/完全正确|部分正确|错误/)
      await essayReviewItem.click()
      await expect(page.locator('.review-list-item.active')).toContainText(`第 ${essayQuestion.questionId} 题`)
      await expect(page.locator('.workspace-meta')).toContainText('主观题')
      await expect(page.locator('.subjective-answer-block')).toContainText(ESSAY_TITLE)

      const batchWrongBookButton = page.getByRole('button', { name: '一键加入 1 道客观错题', exact: true })
      await expect(batchWrongBookButton).toBeVisible()
      await batchWrongBookButton.click()
      await expect(page.getByRole('button', { name: '客观错题已全部加入', exact: true })).toBeVisible()

      const wrongBookPayload = await fetchAuthedJson(request, token, buildExamApiPath('/api/v1/wrong-book', {}, EXAM_CODE))
      expect(Array.isArray(wrongBookPayload?.items)).toBeTruthy()
      expect(wrongBookPayload.items.some((item) => item.questionUid === choiceQuestion.questionUid)).toBeTruthy()

      await page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true }).click()
      await expect(page.locator('.wrong-book-page')).toBeVisible()
      await expect(page.locator('.wrong-book-item', { hasText: `第 ${choiceQuestion.questionId} 题` })).toHaveCount(1)
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
