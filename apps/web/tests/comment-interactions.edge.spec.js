import { expect, test } from '@playwright/test'
import {
  createCredentials,
  deleteAccountByApi,
  getAccessToken,
  getChoiceFixture,
  openChoiceQuestion,
  registerAccount
} from './helpers/userSession'

function extractLikeCount(text) {
  const matches = String(text || '').match(/\d+/g)
  return matches?.length ? Number(matches[matches.length - 1]) : 0
}

async function readLikeCount(likeButton) {
  return extractLikeCount(await likeButton.textContent())
}

const COMMENT_TOKEN_ALPHABET = 'bcdfhjkmnprstuwyz'
const REPEATED_TOKEN_PATTERN = /(.{1,8}?)\1{2,}/

function createSafeCommentToken(length = 12) {
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const token = Array.from(
      { length },
      () => COMMENT_TOKEN_ALPHABET[Math.floor(Math.random() * COMMENT_TOKEN_ALPHABET.length)]
    ).join('')

    if (!REPEATED_TOKEN_PATTERN.test(token)) return token
  }

  return 'bdfhjkmnprst'
}

async function switchToDiscussionTab(page) {
  const discussionTab = page.locator('.drawer-tabbar').getByRole('tab', { name: '讨论' })
  const commentsCard = page.locator('.comments-card')

  for (let attempt = 0; attempt < 3; attempt += 1) {
    await discussionTab.click()
    try {
      await expect(commentsCard).toBeVisible({ timeout: 3000 })
      return
    } catch {
      // 抽屉恢复时可能会被后续状态同步切回题目页，短暂重试一次即可。
    }
  }

  await expect(commentsCard).toBeVisible()
}

async function openDiscussionTab(page, request, credentials) {
  const { year, question } = await getChoiceFixture(request)

  await openChoiceQuestion(page, year, question.questionId, question.subject)
  await page.getByRole('button', { name: '立即登录' }).click()
  await registerAccount(page, credentials)

  await page.locator('.drawer .close-btn').last().click()
  await expect(page.locator('.drawer.open')).toBeHidden()

  await openChoiceQuestion(page, year, question.questionId, question.subject)
  await page.locator('.option-grid .option-btn').first().click()
  await page.getByRole('button', { name: '提交答案' }).click()
  await switchToDiscussionTab(page)
  return { year, question }
}

test.describe.serial('评论深层交互 Edge 测试', () => {
  test('支持回复、点赞失败回滚、删除确认与失败提示', async ({ page, request }) => {
    const credentials = createCredentials('edge_comment_flow', '评论测试员')
    const uniqueToken = createSafeCommentToken()
    const rootCommentText = `评论测试 ${uniqueToken}：我这次把题意、状态定义、边界条件和回退路径分开写，复盘时明显更容易定位失分点。`
    const replyText = `回复测试 ${uniqueToken}：补一条记录，真正容易卡住的不是公式本身，而是中间状态切换时机和判空分支。`
    let accessToken = ''
    let failLikeOnce = true
    let failDeleteOnce = true

    try {
      await page.route('**/api/v1/comments/**', async (route) => {
        const url = route.request().url()
        const method = route.request().method()

        if (method === 'POST' && /\/api\/v1\/comments\/\d+\/like$/.test(url) && failLikeOnce) {
          failLikeOnce = false
          await route.fulfill({
            status: 500,
            contentType: 'application/json',
            body: JSON.stringify({ detail: '点赞服务暂时不可用' })
          })
          return
        }

        if (method === 'DELETE' && /\/api\/v1\/comments\/\d+$/.test(url) && failDeleteOnce) {
          failDeleteOnce = false
          await route.fulfill({
            status: 500,
            contentType: 'application/json',
            body: JSON.stringify({ detail: '删除服务暂时不可用' })
          })
          return
        }

        await route.continue()
      })

      const { year, question } = await openDiscussionTab(page, request, credentials)
      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      const footerInput = page.locator('.comment-footer .footer-input')
      await footerInput.fill(rootCommentText)
      await page.getByRole('button', { name: '发送' }).click()
      await expect(page.locator('.toast')).toContainText('评论已发布')

      const commentLocator = page.locator('.comment-item').filter({ hasText: rootCommentText })
      await expect.poll(async () => await commentLocator.count()).toBe(1)
      const commentItem = commentLocator.first()
      await expect(commentItem).toBeVisible()

      await commentItem.getByRole('button', { name: '回复' }).click()
      await expect(page.locator('.reply-tag')).toContainText(`正在回复：@${credentials.nickname}`)
      await expect(footerInput).toHaveAttribute('placeholder', `回复 @${credentials.nickname}...`)

      await footerInput.fill(replyText)
      await page.getByRole('button', { name: '发送' }).click()
      await expect(page.locator('.toast')).toContainText('回复已发送')

      const replyLocator = commentItem.locator('.reply-item').filter({ hasText: replyText })
      await expect.poll(async () => await replyLocator.count()).toBe(1)
      const replyItem = replyLocator.first()
      await expect(replyItem).toBeVisible()
      await expect(page.locator('.reply-tag')).toHaveCount(0)

      const topLikeButton = commentItem.locator('.like-btn').first()
      await expect(await readLikeCount(topLikeButton)).toBe(0)

      await topLikeButton.click()
      await expect(page.locator('.toast')).toContainText('点赞服务暂时不可用')
      await expect.poll(async () => await readLikeCount(topLikeButton)).toBe(0)
      await expect(topLikeButton).not.toHaveClass(/liked/)

      await topLikeButton.click()
      await expect.poll(async () => await readLikeCount(topLikeButton)).toBe(1)
      await expect(topLikeButton).toHaveClass(/liked/)

      const replyDeleteButton = replyItem.getByRole('button', { name: '删除' })
      await replyDeleteButton.click()
      const deleteDialog = page.getByRole('dialog', { name: '删除评论确认' })
      await expect(deleteDialog).toBeVisible()
      await deleteDialog.getByRole('button', { name: '取消' }).click()
      await expect(deleteDialog).toBeHidden()
      await expect(replyItem).toBeVisible()

      await replyDeleteButton.click()
      await deleteDialog.getByRole('button', { name: '确认删除' }).click()
      await expect(page.locator('.toast')).toContainText('删除服务暂时不可用')
      await expect(deleteDialog).toBeVisible()
      await expect(replyItem).toBeVisible()

      await deleteDialog.getByRole('button', { name: '确认删除' }).click()
      await expect(deleteDialog).toBeHidden()
      await expect(replyItem).toHaveCount(0)
      await expect(page.locator('.toast')).toContainText('评论已删除')

      await page.reload()
      await openChoiceQuestion(page, year, question.questionId, question.subject)
      await switchToDiscussionTab(page)
      await expect(page.locator('.comment-item').filter({ hasText: rootCommentText }).first()).toBeVisible()
      await expect(page.locator('.reply-item').filter({ hasText: replyText })).toHaveCount(0)
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })

  test('后端风控拒绝广告类评论时保留输入并允许改写后发布', async ({ page, request }) => {
    const credentials = createCredentials('edge_comment_moderation', '风控测试员')
    const unsafeCommentText = `加微信 13800138000 领取408资料包 ${Date.now()}`
    const safeCommentText = `风控改写 ${createSafeCommentToken()}：我把状态转移和边界条件拆开复盘后，能更快定位这道题的易错点。`
    let accessToken = ''

    try {
      await openDiscussionTab(page, request, credentials)
      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      const footerInput = page.locator('.comment-footer .footer-input')
      await footerInput.fill(unsafeCommentText)
      await page.getByRole('button', { name: '发送' }).click()

      await expect(page.locator('.toast')).toContainText('评论内容可能包含广告或引流信息')
      await expect(footerInput).toHaveValue(unsafeCommentText)
      await expect(page.locator('.comment-item').filter({ hasText: unsafeCommentText })).toHaveCount(0)

      await footerInput.fill(safeCommentText)
      await page.getByRole('button', { name: '发送' }).click()

      await expect(page.locator('.toast')).toContainText('评论已发布')
      await expect(page.locator('.comment-item').filter({ hasText: safeCommentText }).first()).toBeVisible()
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
