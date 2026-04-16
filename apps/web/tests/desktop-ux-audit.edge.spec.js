import { expect, test } from '@playwright/test'
import { createDesktopUxAuditRunner } from './helpers/desktopUxAudit.js'
import {
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  getAccessToken,
  getChoiceFixture,
  registerAccount
} from './helpers/userSession'

const SOURCE_LINES = {
  examSelectCard: {
    filePath: 'apps/web/src/views/ExamSelectionView.vue',
    line: 222
  },
  resultReviewEntry: {
    filePath: 'apps/web/src/views/ExamResultView.vue',
    line: 225
  },
  appTopBar: {
    filePath: 'apps/web/src/components/AppTopBar.vue',
    line: 48
  },
  avatarDialogSwitch: {
    filePath: 'apps/web/src/components/AvatarDialog.vue',
    line: 261
  },
  wrongBookRemove: {
    filePath: 'apps/web/src/components/wrong-book/WrongBookCollectionPanel.vue',
    line: 135
  }
}

function findWrongOption(question) {
  const correctAnswer = String(question?.answer || '').toUpperCase()
  return Array.isArray(question?.options)
    ? question.options.find((item) => String(item?.key || '').toUpperCase() !== correctAnswer) || null
    : null
}

function escapeRegExp(value) {
  return String(value || '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

test.describe.serial('桌面端用户体验巡检', () => {
  test('生成 408 主线与 396 切科的桌面端 UX 巡检报告', async ({ page, request }) => {
    test.setTimeout(240_000)

    const audit = createDesktopUxAuditRunner()
    const credentials = createCredentials('desktop_ux_audit_user', '桌面巡检员')
    const issueKeys = new Set()
    const { year, question } = await getChoiceFixture(request)
    const wrongOption = findWrongOption(question)
    let accessToken = ''

    expect(wrongOption).toBeTruthy()

    function addProblemOnce(issueKey, payload) {
      if (issueKeys.has(issueKey)) return
      issueKeys.add(issueKey)
      audit.addProblem(payload)
    }

    function hasProblem(issueKey) {
      return issueKeys.has(issueKey)
    }

    try {
      await page.setViewportSize({ width: 1440, height: 1000 })

      await page.goto('/exam-select')
      await expect(page.getByRole('heading', { name: '选择你的专属备考阵地' })).toBeVisible()
      await audit.capture(page, 'S01', '选科首页默认态', {
        fullPage: true,
        name: 'exam-select-default',
        description: '首次进入时的整体信息层级、分类入口与科目卡片。'
      })

      const searchInput = page.getByPlaceholder('搜索科目代码或名称')
      const examCard408 = page.getByRole('button', { name: /408 计科/ }).first()
      const majorTabCandidates = ['专业课', '工学']
      for (const tabName of majorTabCandidates) {
        const tab = page.getByRole('button', { name: tabName, exact: true })
        if (await tab.count()) {
          await tab.click()
          break
        }
      }
      await searchInput.fill('408')
      await expect(examCard408).toBeVisible()
      await audit.capture(page, 'S02', '分类与搜索后的选科态', {
        fullPage: true,
        name: 'exam-select-filtered',
        description: '分类和搜索收敛后的目标科目选择状态。'
      })

      const examCardText = String(await examCard408.textContent())
      if (!/(进入|开始|继续)/.test(examCardText)) {
        addProblemOnce('exam-card-cta', {
          description: '选科卡片整体可点击，但缺少显式进入动作文案。',
          scope: '首次选科与回访选科',
          severity: '中',
          route: '/exam-select',
          screenshot: 'S02',
          cause: '选科页把“进入工作区”完全交给整卡点击承载，视觉上缺少明确 CTA，第一次使用时需要自己判断整张卡是否可点。',
          ...SOURCE_LINES.examSelectCard
        })
      }

      await examCard408.click()
      await expect(page).toHaveURL(/\/mock-exam\?exam=408/)
      await expect(page.getByRole('heading', { name: '登录后继续前往当前页面' })).toBeVisible()
      await audit.capture(page, 'S03', '登录门禁', {
        fullPage: true,
        name: 'protected-login-gate',
        description: '受限页拦截后的落点与下一步引导。'
      })

      await page.getByRole('button', { name: '登录后继续', exact: true }).click()
      const registerDialog = page.getByRole('dialog', { name: '登录' })
      await expect(registerDialog).toBeVisible()
      await audit.capture(page, 'S04', '登录/注册弹窗', {
        name: 'auth-dialog',
        description: '登录弹窗的表单、切换入口与关闭路径。'
      })

      await registerAccount(page, credentials)
      accessToken = await getAccessToken(page)
      expect(accessToken).toBeTruthy()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await audit.capture(page, 'S05', '登录后落点页', {
        fullPage: true,
        name: 'post-login-landing',
        description: '登录完成后是否回到原目标页，并保持考试上下文。'
      })

      await expect(page.locator('.hero-panel')).toBeVisible()
      await audit.capture(page, 'S06', '模考首页默认态', {
        fullPage: true,
        name: 'mock-exam-default',
        description: '年份导航、主 CTA 与历史区在桌面端的默认层级。'
      })

      const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
      await expect(targetYearNavItem).toBeVisible()
      await targetYearNavItem.click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
      await audit.capture(page, 'S07', '选中年份后的模考首页', {
        fullPage: true,
        name: 'mock-exam-year-selected',
        description: '目标年份选中后，当前上下文与主行动是否清晰。'
      })

      const startExamButton = page.locator('.hero-banner').getByRole('button', {
        name: `开始 ${year} 年模考`,
        exact: true
      })
      await expect(startExamButton).toBeVisible()
      await startExamButton.click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await audit.capture(page, 'S08', '答题页初始态', {
        name: 'exam-session-default',
        description: '答题页进入后的题号导航、主操作与返回路径。'
      })

      await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
      await page.getByRole('button', { name: new RegExp(`^${escapeRegExp(String(wrongOption?.key || '').toUpperCase())}`) }).click()
      await expect(page.locator('.save-status')).toContainText('已自动保存')
      await audit.capture(page, 'S09', '已作答并自动保存', {
        name: 'exam-session-saved',
        description: '作答完成后，自动保存反馈与题号状态变化。'
      })

      await page.getByRole('button', { name: '交卷', exact: true }).click()
      const submitDialog = page.getByRole('dialog', { name: '确认交卷？' })
      await expect(submitDialog).toBeVisible()
      await expect(submitDialog).toContainText('交卷后立即评分，主观题答案保留用于复盘。')
      await audit.capture(page, 'S10', '交卷确认弹窗', {
        name: 'exam-submit-confirm',
        description: '交卷前的确认提示、风险说明与主次动作。'
      })
      await page.getByRole('dialog', { name: '确认交卷？' }).getByRole('button', { name: '交卷', exact: true }).click()

      await expect(page.locator('.exam-result-view')).toBeVisible()
      await expect(page.getByText('主观题结果').first()).toBeVisible()
      await audit.capture(page, 'S11', '结果页', {
        fullPage: true,
        name: 'exam-result',
        description: '结果总览、解析入口与返回动作在桌面端的布局。'
      })

      const topStageBox = await page.locator('.result-top-stage').boundingBox()
      const reviewActionBox = await page.locator('.heatmap-actions').boundingBox()
      if (topStageBox && reviewActionBox && reviewActionBox.y > topStageBox.y + topStageBox.height - 24) {
        addProblemOnce('result-review-entry-depth', {
          description: '结果页的复盘入口不在首屏主视觉路径，用户看完成绩后还需要继续向下找下一步。',
          scope: '交卷后进入结果页的继续学习动作',
          severity: '中',
          route: `/mock-exam/result/:sessionId?exam=408&year=${year}`,
          screenshot: 'S11',
          cause: '结果页顶部区域以成绩和统计为主，复盘 CTA 放在客观题明细区，导致“接下来去解析”的动作和主结果信息被分离。',
          ...SOURCE_LINES.resultReviewEntry
        })
      }

      await page.getByRole('button', { name: '仅查看错题解析', exact: true }).click()
      await expect(page.locator('.exam-review-view')).toBeVisible()
      await audit.capture(page, 'S12', '复盘页', {
        fullPage: true,
        name: 'exam-review',
        description: '复盘页的当前题上下文、左右结构与错题本动作。'
      })

      await expect(page.getByRole('button', { name: /一键加入 .*客观错题/ })).toHaveCount(0)
      await page.getByRole('button', { name: '加入错题本', exact: true }).click()
      await expect(page.getByRole('button', { name: '已加入错题本', exact: true })).toBeVisible()

      await page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true }).click()
      await expect(page.locator('.wrong-book-page')).toBeVisible()
      await expect(page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)
      await audit.capture(page, 'S13', '错题本列表', {
        fullPage: true,
        name: 'wrong-book-list',
        description: '错题学科筛选、列表组织与单题入口。'
      })

      const removeButton = page.locator('.wrong-book-remove-btn').first()
      await expect(removeButton).toBeVisible()
      if (String(await removeButton.innerText()).trim() === '★') {
        addProblemOnce('wrong-book-remove-affordance', {
          description: '错题列表中的移出动作只用星号图形表达，单看页面时不容易判断它是移出而不是收藏。',
          scope: '错题本列表的维护动作',
          severity: '轻',
          route: '/wrong-book?exam=408',
          screenshot: 'S13',
          cause: '操作文案只存在于 hover title，静态视觉状态只保留了星号符号，动作语义对普通用户不够直接。',
          ...SOURCE_LINES.wrongBookRemove
        })
      }

      await page.locator('.wrong-book-item').first().getByRole('button', { name: '复盘本题', exact: true }).click()
      await expect(page.locator('.wrong-book-review-view')).toBeVisible()
      await audit.capture(page, 'S14', '错题连续复盘页', {
        fullPage: true,
        name: 'wrong-book-review',
        description: '连续复盘中的返回、继续、重试与解析切换。'
      })

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      const topbarExamSwitchButton = page.locator('.topbar').getByRole('button', { name: '切换科目', exact: true })
      const topbarExamSwitchCount = await topbarExamSwitchButton.count()
      let dialogExamSwitchCount = 0
      let switchActionPath = '通过顶栏在模考/错题间切换 -> 点击顶栏“切换科目” -> 选择 396。'

      if (topbarExamSwitchCount > 0) {
        await audit.capture(page, 'S15', '顶栏切科入口', {
          name: 'topbar-exam-switch',
          description: '切换科目入口是否直接出现在全局顶栏。'
        })
        await topbarExamSwitchButton.click()
      } else {
        await page.locator('.user-pill').click()
        const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
        await expect(avatarDialog).toBeVisible()
        await audit.capture(page, 'S15', '个人资料弹窗', {
          name: 'profile-dialog',
          description: '切换科目入口在个人资料中的位置与可发现性。'
        })

        dialogExamSwitchCount = await avatarDialog.getByRole('button', { name: '切换科目' }).count()
        if (dialogExamSwitchCount > 0) {
          addProblemOnce('exam-switch-depth', {
            description: '切换科目入口埋在个人资料弹窗内，跨考试切换路径偏深。',
            scope: '408 与 396 等考试间的切换',
            severity: '中',
            route: '全局顶栏 / 个人资料弹窗',
            screenshot: 'S15',
            cause: '顶栏只暴露工作区切换，没有直接暴露考试切换；用户需要先点头像，再理解个人资料里的“切换科目”才会找到入口。',
            filePath: `${SOURCE_LINES.appTopBar.filePath} / ${SOURCE_LINES.avatarDialogSwitch.filePath}`,
            line: `${SOURCE_LINES.appTopBar.line} / ${SOURCE_LINES.avatarDialogSwitch.line}`
          })
          await avatarDialog.getByRole('button', { name: '切换科目', exact: true }).click()
          switchActionPath = '通过顶栏在模考/错题间切换 -> 打开个人资料 -> 点击“切换科目” -> 选择 396。'
        }
      }

      await expect(page).toHaveURL(/\/exam-select\?redirect=/)
      await page.getByRole('button', { name: /396 经综/ }).click()
      await expect(page).toHaveURL(/\/mock-exam\?(?:exam=396(?:&year=\d+)?|year=\d+&exam=396)$/)
      await expect(page.getByLabel('396 经综真题墙')).toBeVisible()
      await audit.capture(page, 'S16', '切科后目标页', {
        fullPage: true,
        name: 'exam-switch-396',
        description: '切换到 396 后是否落到正确工作区，并保持用户登录状态。'
      })

      audit.addFlow({
        priority: 'P0',
        name: '首次选科',
        status: '跑通',
        userGoal: '找到自己要学习的考试并进入对应工作区。',
        actionPath: '进入 /exam-select -> 选择“专业课” -> 搜索 408 -> 点击 408 卡片。',
        pageFeedback: '搜索结果收敛到 408，点击卡片后进入带 exam=408 的模考路由。',
        experience: hasProblem('exam-card-cta')
          ? '主路径可理解，但考试卡片缺少显式进入文案，第一次使用时需要自己判断整卡可点。'
          : '考试卡片提供了明确进入动作，首次选科时更容易确认下一步。'
      })
      audit.addFlow({
        priority: 'P0',
        name: '受限页登录',
        status: '跑通',
        userGoal: '登录后继续访问刚才想去的页面。',
        actionPath: '受限页看到登录门禁 -> 点击“登录后继续” -> 在弹窗里切换注册并完成注册。',
        pageFeedback: '注册成功后回到 408 的模考首页，未丢失 exam 上下文。',
        experience: '门禁说明清楚，登录后能回到原目标页，整体顺手。'
      })
      audit.addFlow({
        priority: 'P0',
        name: '模考首页启动',
        status: '跑通',
        userGoal: '选择年份并开始一场整卷训练。',
        actionPath: `进入模考首页 -> 切换到 ${year} 年 -> 点击“开始 ${year} 年模考”。`,
        pageFeedback: '年份切换后 URL 写入 year，上方 Hero CTA 同步变成对应年份的开始动作。',
        experience: '年份与开始动作的联动清楚，主 CTA 明确。'
      })
      audit.addFlow({
        priority: 'P0',
        name: '作答与交卷',
        status: '跑通',
        userGoal: '完成至少一道题的作答并成功交卷。',
        actionPath: `进入 session -> 跳到第 ${question.questionId} 题 -> 选择错误选项 -> 点击交卷并确认。`,
        pageFeedback: '作答后出现“已自动保存”，题号状态变更；交卷后进入结果页。',
        experience: '提交前反馈明确，交卷确认链路顺畅。'
      })
      audit.addFlow({
        priority: 'P0',
        name: '结果页到复盘',
        status: '跑通',
        userGoal: '看完成绩后继续进入解析。',
        actionPath: '进入结果页 -> 点击“仅查看错题解析” -> 进入考试复盘页。',
        pageFeedback: '复盘页成功打开，并自动定位到错误题目列表与加入错题本动作。',
        experience: hasProblem('result-review-entry-depth')
          ? '链路可完成，但下一步 CTA 不在结果页顶部主视觉区，需要继续向下找。'
          : '复盘入口已经前置到首屏主视觉区，看完成绩就能继续进入解析。'
      })
      audit.addFlow({
        priority: 'P1',
        name: '错题本列表到连续复盘',
        status: '跑通',
        userGoal: '把错题沉淀下来，并进入连续复盘。',
        actionPath: '在复盘页批量加入客观错题 -> 切到错题复盘 -> 进入单题复盘页。',
        pageFeedback: '错误题成功出现在错题列表中，连续复盘页提供提交、查看解析与返回列表动作。',
        experience: hasProblem('wrong-book-remove-affordance')
          ? '主流程顺畅，列表与详情之间切换自然；移出动作的图形语义偏弱。'
          : '主流程顺畅，列表维护动作语义也足够直接。'
      })
      audit.addFlow({
        priority: 'P1',
        name: '顶栏切工作区与切科',
        status: '跑通',
        userGoal: '在工作区之间切换，并从 408 切到 396。',
        actionPath: switchActionPath,
        pageFeedback: '切换到 396 后回到 mock-exam 工作区，登录状态保留。',
        experience: hasProblem('exam-switch-depth')
          ? '结果正确，但切科入口藏在个人资料弹窗内，路径比工作区切换更深。'
          : '切科入口已经前置到顶栏，跨考试切换路径和工作区切换保持同一层级。'
      })

      if (hasProblem('result-review-entry-depth')) {
        audit.addSuggestion({
          priority: 1,
          suggestion: '把结果页的复盘入口上提到首屏结果区，并给出更明确的下一步动作。',
          reason: '这是交卷后的直接后续动作，现在位置偏下，容易让用户在看完成绩后停住。',
          relatedProblems: '结果页的复盘入口不在首屏主视觉路径'
        })
      }
      if (hasProblem('exam-card-cta')) {
        audit.addSuggestion({
          priority: 2,
          suggestion: '在选科卡片上增加显式 CTA 文案，如“进入工作区”或“开始学习”。',
          reason: '能降低第一次进入时对“整卡是否可点击”的判断成本。',
          relatedProblems: '选科卡片整体可点击，但缺少显式进入动作文案'
        })
      }
      if (hasProblem('exam-switch-depth')) {
        audit.addSuggestion({
          priority: 3,
          suggestion: '把切换科目入口前置到顶栏或当前考试标签附近，不再只放在个人资料弹窗中。',
          reason: '多考试场景下，切科是工作流动作，不是个人资料动作。',
          relatedProblems: '切换科目入口埋在个人资料弹窗内，跨考试切换路径偏深'
        })
      }
      if (hasProblem('wrong-book-remove-affordance')) {
        audit.addSuggestion({
          priority: 4,
          suggestion: '为错题列表的移出动作补充文字或更明确的图标语义。',
          reason: '静态桌面页面只显示星号时，动作含义需要额外猜测。',
          relatedProblems: '错题列表中的移出动作只用星号图形表达'
        })
      }

      const reportPath = await audit.writeReport()
      console.info(`[desktop-ux-audit] report: ${reportPath}`)
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
