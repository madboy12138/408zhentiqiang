import { expect, test } from '@playwright/test'
import { buildExamPath, openLoginDialogFromProtectedGate } from './helpers/userSession'

const seed = Date.now()
const account = `edge_user_${seed}`
const password = `Pw${seed}!`
const nickname = `Edge测试员${seed}`
const commentText = `Edge 自动化评论 ${seed}`
const SUBJECT_LABELS = ['数据结构', '计算机组成原理', '操作系统', '计算机网络']

function topNav(page) {
  return page.locator('.segmented-nav')
}

async function openFirstQuestion(page) {
  await page.goto(buildExamPath('/practice'))

  for (const label of SUBJECT_LABELS) {
    const chip = page.locator('.subject-switcher .subject-chip').filter({ hasText: label }).first()
    if (await chip.count()) {
      await chip.click()
    }
    const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
    await practiceButton.click()
    await expect(practiceButton).toHaveClass(/active/)
    if (await page.locator('.q-cell').count()) {
      break
    }
  }

  await page.locator('.q-cell').first().waitFor()
  await page.locator('.q-cell').first().click()
  await expect(page.locator('.drawer.open')).toBeVisible()
}

async function closeDrawer(page) {
  const closeButton = page.locator('.drawer .close-btn').last()
  await closeButton.click()
  await expect(page.locator('.drawer.open')).toBeHidden()
}

async function openRegisterDialog(page) {
  const loginDialog = page.getByRole('dialog', { name: '登录' })
  await expect(loginDialog).toBeVisible()
  await loginDialog.getByText('立即注册').click()
  return page.getByRole('dialog', { name: '注册' })
}

async function registerAccount(page) {
  const registerDialog = await openRegisterDialog(page)
  const inputs = registerDialog.locator('input')

  await inputs.nth(0).fill(nickname)
  await inputs.nth(1).fill(account)
  await inputs.nth(2).fill(password)
  await inputs.nth(3).fill(password)
  await registerDialog.getByRole('button', { name: '注册并登录' }).click()

  await expect(registerDialog).toBeHidden()
  await expect(page.locator('.user-pill .user-name')).toHaveText(nickname)
}

test.describe.serial('Edge 冒烟测试', () => {
  test('游客只能看题，受限能力会进入登录门禁并可打开登录', async ({ page }) => {
    await openFirstQuestion(page)

    await expect(page.getByText('游客模式仅支持浏览题目内容')).toBeVisible()
    await expect(page.getByRole('button', { name: '登录后作答' })).toBeVisible()

    await page.getByRole('button', { name: '登录后作答' }).click()
    const loginDialog = page.getByRole('dialog', { name: '登录' })
    await expect(loginDialog).toBeVisible()
    await loginDialog.locator('button.close-btn').click()
    await expect(loginDialog).toBeHidden()

    await closeDrawer(page)
    await topNav(page).getByRole('button', { name: '错题复盘', exact: true }).click()
    await expect(page).toHaveURL(/\/wrong-book(?:\?.*)?$/)
    const gateLoginDialog = await openLoginDialogFromProtectedGate(page)
    await gateLoginDialog.locator('button.close-btn').click()
    await expect(gateLoginDialog).toBeHidden()
  })

  test('登录后可以作答、评论、加入错题并删除账号', async ({ page }) => {
    await openFirstQuestion(page)
    await page.getByRole('button', { name: '立即登录' }).click()

    await registerAccount(page)

    await closeDrawer(page)
    await openFirstQuestion(page)

    const firstOption = page.locator('.option-grid .option-btn').first()
    await firstOption.click()
    await expect(page.getByRole('button', { name: '提交答案' })).toBeEnabled()
    await page.getByRole('button', { name: '提交答案' }).click()

    await expect(page.locator('.analysis')).toBeVisible()
    await expect(page.getByRole('tab', { name: '讨论' })).toBeVisible()
    await page.getByRole('tab', { name: '讨论' }).click()
    await expect(page.locator('.comments-card')).toBeVisible()

    await page.locator('.footer-input').fill(commentText)
    await page.getByRole('button', { name: '发送' }).click()
    const commentItem = page.locator('.comment-item', { hasText: commentText }).first()
    await expect.poll(async () => await commentItem.count()).toBe(1)
    await expect(commentItem).toBeVisible()

    const collectStar = page.locator('.collect-star').first()
    if (!(await collectStar.evaluate((node) => node.classList.contains('active')))) {
      await collectStar.click()
    }

    await closeDrawer(page)
    await topNav(page).getByRole('button', { name: '错题复盘', exact: true }).click()
    await expect(page.locator('.wrong-book-item').first()).toBeVisible()

    await page.locator('.user-pill').click()
    const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
    await expect(avatarDialog).toBeVisible()
    await avatarDialog.getByRole('button', { name: '注销账号' }).click()
    await avatarDialog.getByPlaceholder('请输入登录密码').fill(password)
    await avatarDialog.getByRole('button', { name: '确认注销账号' }).click()

    await expect(page.getByRole('button', { name: '登录' })).toBeVisible()
  })
})
