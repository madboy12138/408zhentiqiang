import { test } from '@playwright/test'
import {
  expectAgentHomeViewportLayout,
  setupLongAgentHomeConversation
} from './agent-home-layout.fixture.js'

test('Agent 首页移动端长对话时输入栏保持在视口内', async ({ page }) => {
  await setupLongAgentHomeConversation(page)
  await expectAgentHomeViewportLayout(page)
})
