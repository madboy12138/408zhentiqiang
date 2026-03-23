import { expect, test } from '@playwright/test'
import {
  closeDrawer,
  createCredentials,
  deleteAccountByApi,
  getAccessToken,
  getChoiceFixture,
  openChoiceQuestion,
  registerAccount
} from './helpers/userSession'

const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

function optionButton(page, optionKey) {
  return page
    .locator('.option-btn', {
      has: page.locator('.option-key', { hasText: new RegExp(`^${optionKey}$`) })
    })
    .first()
}

function getWrongGroupCard(page, subjectKey) {
  return page.locator('.wrong-group-card').filter({
    has: page.getByRole('heading', { name: SUBJECT_LABEL_MAP[subjectKey] || subjectKey })
  })
}

test.describe.serial('错题本空态与分组边界 Edge 测试', () => {
  test('错题本会展示全空态，并在仅一个学科有错题时保持分组边界清晰', async ({ page, request }) => {
    const credentials = createCredentials('wrong_boundary_user', '错题边界测试员')
    const { year, question } = await getChoiceFixture(request)
    const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
    const correctOption = String(question.answer || '').trim()
    const wrongOption = optionKeys.find((key) => key && key !== correctOption) || optionKeys[0]
    const targetSubject = String(question.subject || 'ds')
    let accessToken = ''

    expect(wrongOption).not.toBe('')

    try {
      await page.goto('/')
      await page.getByRole('button', { name: '登录' }).click()
      await registerAccount(page, credentials)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
      await expect(page.locator('.wrong-group-card')).toHaveCount(4)
      await expect(page.locator('.head-count strong')).toHaveText('0')
      await expect(page.locator('.wrong-empty')).toHaveCount(4)
      await expect(page.locator('.wrong-group-head span').filter({ hasText: '0 题' })).toHaveCount(4)

      await openChoiceQuestion(page, year, question.questionId, question.subject)
      await optionButton(page, wrongOption).click()
      await page.getByRole('button', { name: '提交答案' }).click()
      await closeDrawer(page)

      await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
      await expect(page.locator('.head-count strong')).toHaveText('1')
      await expect(page.locator('.wrong-group-card')).toHaveCount(4)

      const targetGroup = getWrongGroupCard(page, targetSubject)
      await expect(targetGroup).toBeVisible()
      await expect(targetGroup.locator('.wrong-group-head span')).toHaveText('1 题')
      await expect(targetGroup.locator('.wrong-cell')).toHaveCount(1)
      await expect(targetGroup.locator('.wrong-empty')).toHaveCount(0)

      const otherSubjects = Object.keys(SUBJECT_LABEL_MAP).filter((subjectKey) => subjectKey !== targetSubject)
      for (const subjectKey of otherSubjects) {
        const groupCard = getWrongGroupCard(page, subjectKey)
        await expect(groupCard).toBeVisible()
        await expect(groupCard.locator('.wrong-group-head span')).toHaveText('0 题')
        await expect(groupCard.locator('.wrong-empty')).toHaveCount(1)
        await expect(groupCard.locator('.wrong-cell')).toHaveCount(0)
      }
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
