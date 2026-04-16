import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const repoRoot = path.resolve(__dirname, '../../../..')

export const DEFAULT_DESKTOP_UX_AUDIT_ROOT = path.resolve(repoRoot, 'output', 'playwright', 'desktop-ux-audit')
export const DEFAULT_DESKTOP_UX_AUDIT_REPORT_NAME = 'desktop-ux-audit-report.md'

function toStringValue(value) {
  return String(value ?? '').trim()
}

function normalizeText(value) {
  return toStringValue(value).replace(/\r\n/g, '\n')
}

function collapseWhitespace(value) {
  return normalizeText(value).replace(/\s+/g, ' ').trim()
}

function slugifySegment(value, fallback = 'item') {
  const text = collapseWhitespace(value)
  const normalized = text
    .replace(/[<>:"/\\|?*\x00-\x1F]/g, '-')
    .replace(/\.+$/g, '')
    .replace(/-+/g, '-')
    .replace(/^\s+|\s+$/g, '')

  return normalized || fallback
}

function zeroPad(value, width = 2) {
  const safeWidth = Math.max(1, Math.floor(Number(width || 2)))
  const safeValue = Math.max(0, Math.floor(Number(value || 0)))
  return String(safeValue).padStart(safeWidth, '0')
}

function normalizeSeverity(value) {
  const text = collapseWhitespace(value)
  if (!text) return '中'
  if (/^(严重|高|critical|criticality|blocker)$/i.test(text)) return '严重'
  if (/^(中|medium|moderate|normal)$/i.test(text)) return '中'
  if (/^(轻|low|minor|trivial)$/i.test(text)) return '轻'
  return text
}

function normalizePathList(value) {
  if (Array.isArray(value)) {
    return value.map((item) => collapseWhitespace(item)).filter(Boolean).join(' > ')
  }

  return collapseWhitespace(value)
}

function normalizeMaybeNumber(value) {
  if (value === '' || value == null) return ''
  const num = Number(value)
  return Number.isFinite(num) ? String(num) : collapseWhitespace(value)
}

function escapeMarkdownCell(value) {
  return normalizeText(value)
    .replace(/\|/g, '\\|')
    .replace(/\n+/g, '<br>')
}

function toTable(headers, rows) {
  const safeHeaders = headers.map((header) => escapeMarkdownCell(header))
  const separator = safeHeaders.map(() => '---')
  const body = rows.length > 0
    ? rows.map((row) => `| ${row.map((cell) => escapeMarkdownCell(cell)).join(' | ')} |`)
    : [`| ${safeHeaders.map(() => '暂无').join(' | ')} |`]

  return [
    `| ${safeHeaders.join(' | ')} |`,
    `| ${separator.join(' | ')} |`,
    ...body
  ].join('\n')
}

function renderMaybeList(value) {
  if (Array.isArray(value)) {
    const items = value.map((item) => collapseWhitespace(item)).filter(Boolean)
    if (!items.length) return '无'
    return items.map((item) => `- ${item}`).join('\n')
  }

  const text = collapseWhitespace(value)
  return text || '无'
}

function normalizeScreenshotReference(item, screenshotIndex) {
  if (!item) return null

  if (typeof item === 'string') {
    const label = collapseWhitespace(item)
    return {
      order: screenshotIndex + 1,
      id: slugifySegment(item, `screenshot-${zeroPad(screenshotIndex + 1)}`),
      title: label,
      path: ''
    }
  }

  return {
    order: Number.isFinite(Number(item?.order)) ? Number(item.order) : screenshotIndex + 1,
    id: slugifySegment(item?.id || item?.name || item?.title || `screenshot-${zeroPad(screenshotIndex + 1)}`),
    title: collapseWhitespace(item?.title || item?.label || item?.name || item?.id || ''),
    path: collapseWhitespace(item?.path || '')
  }
}

function normalizeFlowRecord(flow, index) {
  const order = Number.isFinite(Number(flow?.order)) ? Number(flow.order) : index + 1
  const screenshots = Array.isArray(flow?.screenshots)
    ? flow.screenshots.map((item, screenshotIndex) => normalizeScreenshotReference(item, screenshotIndex)).filter(Boolean)
    : []

  return {
    order,
    id: slugifySegment(flow?.id || `flow-${zeroPad(order)}`),
    title: collapseWhitespace(flow?.title || flow?.name || `流程 ${order}`),
    userGoal: collapseWhitespace(flow?.userGoal || flow?.goal || ''),
    operationPath: normalizePathList(flow?.operationPath || flow?.path || flow?.steps || ''),
    pageFeedback: normalizeText(flow?.pageFeedback || flow?.feedback || ''),
    evaluation: collapseWhitespace(flow?.evaluation || flow?.comment || ''),
    result: collapseWhitespace(flow?.result || flow?.status || ''),
    severity: normalizeSeverity(flow?.severity || ''),
    priority: normalizeMaybeNumber(flow?.priority || ''),
    screenshots,
    notes: collapseWhitespace(flow?.notes || '')
  }
}

function normalizeScreenshotRecord(screenshot, index) {
  const order = Number.isFinite(Number(screenshot?.order)) ? Number(screenshot.order) : index + 1

  return {
    order,
    id: slugifySegment(screenshot?.id || `shot-${zeroPad(order)}`),
    title: collapseWhitespace(screenshot?.title || screenshot?.label || screenshot?.name || `截图 ${order}`),
    flowId: slugifySegment(screenshot?.flowId || screenshot?.flow || ''),
    page: collapseWhitespace(screenshot?.page || screenshot?.route || ''),
    note: normalizeText(screenshot?.note || screenshot?.description || ''),
    path: collapseWhitespace(screenshot?.path || ''),
    fullPage: Boolean(screenshot?.fullPage),
    viewport: screenshot?.viewport && typeof screenshot.viewport === 'object'
      ? {
          width: Number(screenshot.viewport.width || 0),
          height: Number(screenshot.viewport.height || 0)
        }
      : null
  }
}

function normalizeIssueRecord(issue, index) {
  const order = Number.isFinite(Number(issue?.order)) ? Number(issue.order) : index + 1

  return {
    order,
    id: slugifySegment(issue?.id || `issue-${zeroPad(order)}`),
    description: collapseWhitespace(issue?.description || issue?.title || issue?.problem || ''),
    impactRange: collapseWhitespace(issue?.impactRange || issue?.scope || issue?.impact || ''),
    severity: normalizeSeverity(issue?.severity || ''),
    page: collapseWhitespace(issue?.page || issue?.route || ''),
    screenshot: collapseWhitespace(issue?.screenshot || issue?.evidence || ''),
    cause: normalizeText(issue?.cause || issue?.reason || ''),
    filePath: collapseWhitespace(issue?.filePath || issue?.file || ''),
    lineNumber: normalizeMaybeNumber(issue?.lineNumber ?? issue?.line ?? ''),
    evidence: renderMaybeList(issue?.evidence || issue?.proof || []),
    flowId: slugifySegment(issue?.flowId || issue?.flow || ''),
    recommendation: collapseWhitespace(issue?.recommendation || '')
  }
}

export function createDesktopUxAuditWorkspace(options = {}) {
  const rootDir = path.resolve(
    toStringValue(options.rootDir || process.env.DESKTOP_UX_AUDIT_ROOT || DEFAULT_DESKTOP_UX_AUDIT_ROOT)
  )
  const runId = slugifySegment(
    options.runId ||
      options.runName ||
      process.env.DESKTOP_UX_AUDIT_RUN_ID ||
      `desktop-ux-audit-${new Date().toISOString().replace(/[:.]/g, '-')}`
  )
  const runDir = path.join(rootDir, runId)
  const screenshotDir = path.join(runDir, 'screenshots')
  const reportDir = path.join(runDir, 'reports')
  const reportFileName = slugifySegment(
    options.reportFileName || DEFAULT_DESKTOP_UX_AUDIT_REPORT_NAME,
    DEFAULT_DESKTOP_UX_AUDIT_REPORT_NAME
  )
  const reportPath = path.join(reportDir, reportFileName)

  return {
    rootDir,
    runId,
    runDir,
    screenshotDir,
    reportDir,
    reportFileName,
    reportPath
  }
}

export async function ensureDesktopUxAuditWorkspace(workspaceOrOptions = {}) {
  const workspace = workspaceOrOptions.rootDir && workspaceOrOptions.runDir
    ? workspaceOrOptions
    : createDesktopUxAuditWorkspace(workspaceOrOptions)

  await mkdir(workspace.screenshotDir, { recursive: true })
  await mkdir(workspace.reportDir, { recursive: true })

  return workspace
}

export function buildDesktopUxAuditScreenshotFileName(descriptor = {}) {
  const index = Number.isFinite(Number(descriptor.index))
    ? Number(descriptor.index)
    : Number(descriptor.order || descriptor.sequence || 0)
  const parts = [
    zeroPad(index || 1, descriptor.width || 2),
    slugifySegment(descriptor.flowId || descriptor.flow || 'flow'),
    slugifySegment(descriptor.stepId || descriptor.step || descriptor.label || descriptor.title || 'step'),
    descriptor.title ? slugifySegment(descriptor.title) : '',
    descriptor.variant ? slugifySegment(descriptor.variant) : ''
  ].filter(Boolean)

  const ext = slugifySegment(descriptor.ext || descriptor.extension || 'png')
  return `${parts.join('-')}.${ext === 'png' ? 'png' : ext}`
}

export function buildDesktopUxAuditScreenshotPath(workspaceOrOptions, descriptor = {}) {
  const workspace = workspaceOrOptions.rootDir && workspaceOrOptions.runDir
    ? workspaceOrOptions
    : createDesktopUxAuditWorkspace(workspaceOrOptions)

  return path.join(workspace.screenshotDir, buildDesktopUxAuditScreenshotFileName(descriptor))
}

export async function captureDesktopUxAuditScreenshot(page, workspaceOrOptions, descriptor = {}) {
  if (!page || typeof page.screenshot !== 'function') {
    throw new Error('captureDesktopUxAuditScreenshot 需要一个支持 screenshot() 的 page 对象')
  }

  const workspace = await ensureDesktopUxAuditWorkspace(workspaceOrOptions)
  const filePath = buildDesktopUxAuditScreenshotPath(workspace, descriptor)
  await page.screenshot({
    path: filePath,
    fullPage: descriptor.fullPage ?? true
  })

  return {
    id: slugifySegment(descriptor.id || path.basename(filePath, path.extname(filePath))),
    title: collapseWhitespace(descriptor.title || descriptor.label || descriptor.step || path.basename(filePath)),
    flowId: slugifySegment(descriptor.flowId || descriptor.flow || ''),
    page: collapseWhitespace(descriptor.page || descriptor.route || ''),
    note: normalizeText(descriptor.note || descriptor.description || ''),
    path: filePath,
    fullPage: Boolean(descriptor.fullPage ?? true),
    viewport: descriptor.viewport && typeof descriptor.viewport === 'object'
      ? {
          width: Number(descriptor.viewport.width || 0),
          height: Number(descriptor.viewport.height || 0)
        }
      : null
  }
}

function sortByOrderThenId(left, right) {
  if (left.order !== right.order) return left.order - right.order
  return String(left.id).localeCompare(String(right.id), 'zh-Hans-CN')
}

function buildFlowTableRows(flows) {
  return flows.map((flow) => [
    `${zeroPad(flow.order)}. ${flow.title}`,
    flow.userGoal || '无',
    flow.operationPath || '无',
    flow.pageFeedback || '无',
    flow.evaluation || '无',
    flow.result || '未标记'
  ])
}

function buildRunStatusRows(flows) {
  return flows.map((flow) => [
    `${zeroPad(flow.order)}. ${flow.title}`,
    flow.result || '未标记',
    renderMaybeList(flow.screenshots.map((item) => item?.title || item?.id || item)),
    flow.notes || '无'
  ])
}

function buildScreenshotRows(screenshots) {
  return screenshots.map((screenshot) => [
    `${zeroPad(screenshot.order)}. ${screenshot.id}`,
    screenshot.page || '无',
    screenshot.note || screenshot.title || '无',
    screenshot.path || '无',
    screenshot.flowId || '无'
  ])
}

function buildIssueRows(issues) {
  return issues.map((issue) => [
    `${zeroPad(issue.order)}. ${issue.description || '未命名问题'}`,
    issue.impactRange || '无',
    issue.severity || '中',
    issue.page || '无',
    issue.screenshot || '无',
    issue.cause || '无',
    issue.filePath || '无',
    issue.lineNumber || '无'
  ])
}

function buildIssueCauseRows(issues) {
  return issues.map((issue) => [
    `${zeroPad(issue.order)}. ${issue.description || '未命名问题'}`,
    issue.cause || '无',
    issue.page || '无',
    issue.screenshot || '无'
  ])
}

function buildRecommendationRows(issues, recommendations = []) {
  const normalizedRecommendations = Array.isArray(recommendations)
    ? recommendations.map((item, index) => ({
        order: Number.isFinite(Number(item?.order)) ? Number(item.order) : index + 1,
        id: slugifySegment(item?.id || item?.title || item?.action || item?.name || `recommendation-${zeroPad(index + 1)}`),
        title: collapseWhitespace(item?.title || item?.action || item?.name || ''),
        reason: collapseWhitespace(item?.reason || item?.why || ''),
        issueRefs: renderMaybeList(item?.issueRefs || item?.issues || [])
      }))
    : []

  if (normalizedRecommendations.length > 0) {
    return normalizedRecommendations.sort(sortByOrderThenId).map((item) => [
      zeroPad(item.order),
      item.title || '未命名建议',
      item.reason || '无',
      item.issueRefs || '无'
    ])
  }

  const severityWeight = { 严重: 0, 中: 1, 轻: 2 }
  const sortedIssues = [...issues].sort((left, right) => {
    const leftWeight = severityWeight[left.severity] ?? 9
    const rightWeight = severityWeight[right.severity] ?? 9
    if (leftWeight !== rightWeight) return leftWeight - rightWeight
    return left.order - right.order
  })

  return sortedIssues.map((issue, index) => {
    const action =
      issue.severity === '严重'
        ? '先修主链路阻断点'
        : issue.severity === '中'
          ? '优先补齐引导和状态反馈'
          : '后续优化视觉层级和细节'

    return [
      zeroPad(index + 1),
      action,
      issue.description || '无',
      renderMaybeList([issue.page, issue.screenshot].filter(Boolean))
    ]
  })
}

export function normalizeDesktopUxAuditReport(report = {}) {
  const flows = Array.isArray(report.flows) ? report.flows.map(normalizeFlowRecord).sort(sortByOrderThenId) : []
  const screenshots = Array.isArray(report.screenshots)
    ? report.screenshots.map(normalizeScreenshotRecord).sort(sortByOrderThenId)
    : []
  const issues = Array.isArray(report.issues) ? report.issues.map(normalizeIssueRecord).sort(sortByOrderThenId) : []

  return {
    title: collapseWhitespace(report.title || '桌面端 UX 巡检报告'),
    subtitle: collapseWhitespace(report.subtitle || ''),
    summary: collapseWhitespace(report.summary || ''),
    flows,
    screenshots,
    issues,
    recommendations: Array.isArray(report.recommendations)
      ? report.recommendations.map((item, index) => ({
          order: Number.isFinite(Number(item?.order)) ? Number(item.order) : index + 1,
          id: slugifySegment(item?.id || item?.title || item?.action || item?.name || `recommendation-${zeroPad(index + 1)}`),
          title: collapseWhitespace(item?.title || item?.action || item?.name || ''),
          reason: collapseWhitespace(item?.reason || item?.why || ''),
          issueRefs: renderMaybeList(item?.issueRefs || item?.issues || [])
        }))
      : []
  }
}

export function renderDesktopUxAuditMarkdownReport(report = {}, options = {}) {
  const normalized = normalizeDesktopUxAuditReport(report)
  const generatedAt = collapseWhitespace(options.generatedAt || report.generatedAt || new Date().toLocaleString('zh-CN'))
  const reportTitle = normalized.title || '桌面端 UX 巡检报告'
  const lines = [
    `# ${reportTitle}`,
    normalized.subtitle ? `\n${normalized.subtitle}` : '',
    `\n生成时间：${generatedAt}`
  ]

  if (normalized.summary) {
    lines.push(`\n## 摘要\n${normalized.summary}`)
  }

  lines.push(
    `\n## 1. 巡检过的流程`,
    buildFlowTableRows(normalized.flows).length
      ? `\n${toTable(['流程', '用户当前目标', '实际操作路径', '页面反馈', '体验评价', '结果'], buildFlowTableRows(normalized.flows))}`
      : '\n暂无流程记录'
  )

  lines.push(
    `\n## 2. 流程是否跑通`,
    buildRunStatusRows(normalized.flows).length
      ? `\n${toTable(['流程', '结果', '关键截图', '备注'], buildRunStatusRows(normalized.flows))}`
      : '\n暂无跑通记录'
  )

  lines.push(
    `\n## 3. 截图清单与页面说明`,
    buildScreenshotRows(normalized.screenshots).length
      ? `\n${toTable(['编号', '页面', '页面说明', '文件', '关联流程'], buildScreenshotRows(normalized.screenshots))}`
      : '\n暂无截图记录'
  )

  lines.push(`\n## 4. 体验问题（严重 / 中 / 轻）`)
  if (normalized.issues.length) {
    const grouped = normalized.issues.reduce((acc, issue) => {
      const key = issue.severity || '中'
      if (!acc[key]) acc[key] = []
      acc[key].push(issue)
      return acc
    }, {})

    for (const severity of ['严重', '中', '轻']) {
      const bucket = grouped[severity] || []
      lines.push(`\n### ${severity}`)
      lines.push(
        bucket.length
          ? `\n${toTable(['问题描述', '影响范围', '严重程度', '页面/路由', '证据截图', '成因推测', '文件路径', '行号'], buildIssueRows(bucket))}`
          : '\n暂无'
      )
    }
  } else {
    lines.push('\n暂无问题记录')
  }

  lines.push(`\n## 5. 每个问题的成因推测`)
  lines.push(
    normalized.issues.length
      ? `\n${toTable(['问题描述', '成因推测', '页面/路由', '证据截图'], buildIssueCauseRows(normalized.issues))}`
      : '\n暂无问题记录'
  )

  lines.push(`\n## 6. 优先修复建议（先做什么最值）`)
  const recommendationRows = buildRecommendationRows(normalized.issues, normalized.recommendations)
  lines.push(
    recommendationRows.length
      ? `\n${toTable(['优先级', '建议', '原因', '关联问题'], recommendationRows)}`
      : '\n暂无建议'
  )

  return lines.filter(Boolean).join('\n')
}

export async function writeDesktopUxAuditMarkdownReport(target, report = {}, options = {}) {
  const workspaceInput = target?.reportPath
    ? target
    : (target && Object.keys(target).length > 0 ? target : options)
  const workspace = await ensureDesktopUxAuditWorkspace(workspaceInput)

  const markdown = renderDesktopUxAuditMarkdownReport(report, options)
  await writeFile(workspace.reportPath, `${markdown}\n`, 'utf8')

  return {
    ...workspace,
    markdown,
    reportPath: workspace.reportPath
  }
}

export function createDesktopUxAuditRecorder(options = {}) {
  const workspace = createDesktopUxAuditWorkspace(options)
  const flows = []
  const screenshots = []
  const issues = []
  const flowIndexById = new Map()
  const screenshotIndexById = new Map()
  const issueIndexById = new Map()

  function addFlow(flow) {
    const record = normalizeFlowRecord(flow, flows.length)
    if (flowIndexById.has(record.id)) {
      const existingIndex = flowIndexById.get(record.id)
      flows[existingIndex] = { ...flows[existingIndex], ...record }
      return flows[existingIndex]
    }

    flowIndexById.set(record.id, flows.length)
    flows.push(record)
    return record
  }

  function addScreenshot(screenshot) {
    const record = normalizeScreenshotRecord(screenshot, screenshots.length)
    if (screenshotIndexById.has(record.id)) {
      const existingIndex = screenshotIndexById.get(record.id)
      screenshots[existingIndex] = { ...screenshots[existingIndex], ...record }
      return screenshots[existingIndex]
    }

    screenshotIndexById.set(record.id, screenshots.length)
    screenshots.push(record)

    if (record.flowId && flowIndexById.has(record.flowId)) {
      const flow = flows[flowIndexById.get(record.flowId)]
      const nextScreenshots = Array.isArray(flow.screenshots) ? flow.screenshots.slice() : []
      if (!nextScreenshots.some((item) => item.id === record.id)) {
        nextScreenshots.push({ id: record.id, title: record.title, path: record.path })
        flow.screenshots = nextScreenshots
      }
    }

    return record
  }

  function addIssue(issue) {
    const record = normalizeIssueRecord(issue, issues.length)
    if (issueIndexById.has(record.id)) {
      const existingIndex = issueIndexById.get(record.id)
      issues[existingIndex] = { ...issues[existingIndex], ...record }
      return issues[existingIndex]
    }

    issueIndexById.set(record.id, issues.length)
    issues.push(record)
    return record
  }

  async function capture(page, descriptor = {}) {
    const screenshot = await captureDesktopUxAuditScreenshot(page, workspace, {
      ...descriptor,
      index: descriptor.index ?? screenshots.length + 1
    })
    return addScreenshot(screenshot)
  }

  async function writeReport(report = {}, options = {}) {
    const merged = normalizeDesktopUxAuditReport({
      ...report,
      flows: report.flows || flows,
      screenshots: report.screenshots || screenshots,
      issues: report.issues || issues
    })
    const result = await writeDesktopUxAuditMarkdownReport(workspace, merged, options)
    return {
      ...result,
      flows: merged.flows,
      screenshots: merged.screenshots,
      issues: merged.issues
    }
  }

  function snapshot() {
    return normalizeDesktopUxAuditReport({
      ...workspace,
      flows,
      screenshots,
      issues
    })
  }

  return {
    workspace,
    addFlow,
    addScreenshot,
    addIssue,
    capture,
    snapshot,
    writeReport
  }
}

export function createDesktopUxAuditRunner(options = {}) {
  const recorder = createDesktopUxAuditRecorder(options)
  const recommendations = []

  return {
    meta: {
      runId: recorder.workspace.runId,
      runRoot: recorder.workspace.runDir,
      screenshotRoot: recorder.workspace.screenshotDir,
      reportPath: recorder.workspace.reportPath
    },
    async capture(page, code, pageSummary, options = {}) {
      const screenshot = await recorder.capture(page, {
        id: code,
        flowId: options.flowId || '',
        stepId: code,
        title: pageSummary,
        page: pageSummary,
        note: options.description || '',
        fullPage: options.fullPage ?? true,
        variant: options.name || ''
      })

      return {
        code,
        relativePath: path.relative(recorder.workspace.runDir, screenshot.path).replace(/\\/g, '/'),
        absolutePath: screenshot.path
      }
    },
    addFlow(flow) {
      return recorder.addFlow({
        id: flow.id || flow.name,
        title: flow.name,
        userGoal: flow.userGoal,
        operationPath: flow.actionPath,
        pageFeedback: flow.pageFeedback,
        evaluation: flow.experience,
        result: flow.status,
        priority: flow.priority,
        notes: flow.notes || ''
      })
    },
    addProblem(problem) {
      return recorder.addIssue({
        id: problem.id || problem.description,
        description: problem.description,
        impactRange: problem.scope,
        severity: problem.severity,
        page: problem.route,
        screenshot: problem.screenshot,
        cause: problem.cause,
        filePath: problem.filePath,
        lineNumber: problem.line
      })
    },
    addSuggestion(suggestion) {
      recommendations.push({
        order: suggestion.priority,
        title: suggestion.suggestion,
        reason: suggestion.reason,
        issueRefs: suggestion.relatedProblems
      })
    },
    async writeReport(report = {}, options = {}) {
      const result = await recorder.writeReport(
        {
          title: report.title || '桌面端用户体验巡检报告',
          subtitle: report.subtitle || '',
          summary: report.summary || '',
          recommendations: report.recommendations || recommendations
        },
        options
      )

      return result.reportPath
    }
  }
}

export default {
  DEFAULT_DESKTOP_UX_AUDIT_ROOT,
  DEFAULT_DESKTOP_UX_AUDIT_REPORT_NAME,
  buildDesktopUxAuditScreenshotFileName,
  buildDesktopUxAuditScreenshotPath,
  captureDesktopUxAuditScreenshot,
  createDesktopUxAuditRunner,
  createDesktopUxAuditRecorder,
  createDesktopUxAuditWorkspace,
  ensureDesktopUxAuditWorkspace,
  normalizeDesktopUxAuditReport,
  renderDesktopUxAuditMarkdownReport,
  writeDesktopUxAuditMarkdownReport
}
