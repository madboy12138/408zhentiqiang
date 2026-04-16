import { computed, reactive, ref } from 'vue'
import { emitQuestionBankUpdate } from '../../../utils/questionBankSync'
import { getExamName } from '../../utils/examConfig'
import { hasRubricContent, normalizeGradingRubric } from '../../utils/gradingRubric'
import {
  previewQuestionDraft,
  publishQuestionDraft,
  saveQuestionMarkdown
} from '../../../repositories/adminAuthoringRepository'

export function useAuthoringPreviewPublishModel({
  auth,
  draftModel,
  errorText,
  successText,
  clearFeedback,
  setMessage,
  handleAuthFailure,
  syncResultItem
}) {
  const loadingAction = ref('')
  const preview = ref(null)
  const lastPreviewSignature = ref('')
  const copySuccess = ref('')

  function summarizeBlankRubric(rawValue, fallback = 'published') {
    const rubric = normalizeGradingRubric(rawValue, fallback, { questionType: draftModel.form.questionType })
    const extension = rubric?.extension || {}
    const aliasCount = Array.isArray(extension.acceptedAliases) ? extension.acceptedAliases.length : 0
    const correctAnswer = String(extension.correctAnswer || '').trim()
    if (!correctAnswer) return '未填写标准答案'
    return aliasCount > 0 ? `已填写标准答案，含 ${aliasCount} 个等价答案` : '已填写标准答案'
  }

  const previewQuestion = computed(() => preview.value?.question || null)
  const markdownOutput = computed(() => preview.value?.markdown || '')
  const currentPayloadSignature = computed(() => JSON.stringify(draftModel.buildPayload()))
  const previewDirty = computed(
    () => Boolean(preview.value) && Boolean(lastPreviewSignature.value) && lastPreviewSignature.value !== currentPayloadSignature.value
  )
  const readinessChecklist = computed(() => [
    {
      label: '基本信息',
      ok:
        draftModel.hasDraftExam &&
        Number(draftModel.form.year) > 0 &&
        Number(draftModel.form.questionId) > 0 &&
        Boolean(draftModel.form.section) &&
        Boolean(draftModel.form.questionType) &&
        Boolean(draftModel.form.answerType) &&
        Boolean(draftModel.form.title.trim()),
      detail: draftModel.hasDraftExam
        ? `${draftModel.form.year || '-'} / ${draftModel.form.questionId || '-'} / ${draftModel.form.title.trim() ? '已填写标题' : '待填写标题'}`
        : '请选择考试'
    },
    {
      label: '题型与分值',
      ok:
        Boolean(draftModel.form.answerType) &&
        Boolean(draftModel.form.questionType) &&
        Boolean(draftModel.form.section) &&
        Number(draftModel.form.score) > 0,
      detail:
        Number(draftModel.form.score) > 0
          ? `${draftModel.questionTypeLabel(draftModel.form.examCode, draftModel.form.questionType)} / ${draftModel.answerTypeLabel(draftModel.form.answerType)} / ${draftModel.form.score} 分`
          : '请明确填写分值'
    },
    {
      label: '知识点',
      ok: draftModel.pointIds.length > 0,
      detail: draftModel.pointIds.length ? `${draftModel.pointIds.length} 个知识点` : '至少填写 1 个知识点'
    },
    {
      label: '题干',
      ok: Boolean(draftModel.form.stem.trim()),
      detail: draftModel.form.stem.trim() ? `${draftModel.form.stem.trim().length} 字内容` : '题干不能为空'
    },
    draftModel.isChoice
      ? {
          label: '选项与答案',
          ok: draftModel.choiceOptions.length >= 2 && draftModel.availableAnswerKeys.includes(draftModel.form.answer),
          detail:
            draftModel.choiceOptions.length >= 2
              ? `${draftModel.choiceOptions.length} 个选项，答案 ${draftModel.form.answer || '-'}`
              : '至少保留 2 个有效选项'
        }
      : draftModel.isBlank
        ? {
            label: '公式答案',
            ok: hasRubricContent(draftModel.form.gradingRubric, { questionType: draftModel.form.questionType }),
            detail: hasRubricContent(draftModel.form.gradingRubric, { questionType: draftModel.form.questionType })
              ? summarizeBlankRubric(draftModel.form.gradingRubric, 'published')
              : hasRubricContent(draftModel.form.gradingRubricDraft, { questionType: draftModel.form.questionType })
                ? `已有草稿待发布（${summarizeBlankRubric(draftModel.form.gradingRubricDraft, 'draft')}）`
                : '尚未填写标准答案'
          }
        : {
          label: '展示小问',
          ok: draftModel.subQuestions.length > 0 || Boolean(draftModel.form.analysis.trim()),
          detail: draftModel.subQuestions.length ? `${draftModel.subQuestions.length} 个小问` : 'AI 可根据题干自动识别小问'
        },
    ...(draftModel.isChoice || draftModel.isBlank
      ? []
      : [
          {
            label: '评分依据流程',
            ok: hasRubricContent(draftModel.form.gradingRubric, { questionType: draftModel.form.questionType }),
            detail: hasRubricContent(draftModel.form.gradingRubric, { questionType: draftModel.form.questionType })
              ? `正式评分依据已发布（${draftModel.form.gradingRubric.subQuestions.length} 个评分小项）`
              : hasRubricContent(draftModel.form.gradingRubricDraft, { questionType: draftModel.form.questionType })
                ? `已有草稿待审核（${draftModel.form.gradingRubricDraft.subQuestions.length} 个评分小项）`
                : '尚未生成评分依据草稿'
          }
        ]),
    {
      label: '解析',
      ok: Boolean(draftModel.form.analysis.trim()),
      detail: draftModel.form.analysis.trim() ? `${draftModel.form.analysis.trim().length} 字解析` : '可稍后补充解析'
    }
  ])
  const readinessSummary = computed(() => {
    const checklist = readinessChecklist.value
    const pendingItems = checklist.filter((item) => !item.ok)
    const completedCount = checklist.length - pendingItems.length
    const totalCount = checklist.length

    if (!pendingItems.length) {
      return {
        completedCount,
        totalCount,
        summaryText: '已满足发布前检查',
        isComplete: true
      }
    }

    const visibleLabels = pendingItems.slice(0, 2).map((item) => item.label)
    const remainingCount = pendingItems.length - visibleLabels.length
    const summaryText =
      remainingCount > 0
        ? `待补充：${visibleLabels.join('、')}，等 ${remainingCount} 项待补充`
        : `待补充：${visibleLabels.join('、')}`

    return {
      completedCount,
      totalCount,
      summaryText,
      isComplete: false
    }
  })
  const canPublish = computed(() => draftModel.hasDraftExam && readinessSummary.value.isComplete)
  const publishStatusText = computed(() => (
    !draftModel.hasDraftExam
      ? '请选择考试'
      : readinessSummary.value.isComplete
        ? '已满足发布前检查，可直接发布。'
        : readinessSummary.value.summaryText
  ))
  const publishDisabledReason = computed(() => {
    if (canPublish.value) return ''
    if (!draftModel.hasDraftExam) return '请选择考试'
    return readinessSummary.value.summaryText
  })
  const previewActionLabel = computed(() => {
    const hasPendingPreview = Boolean(preview.value) && previewDirty.value
    if (loadingAction.value === 'preview') {
      return hasPendingPreview ? '刷新中...' : '生成中...'
    }
    return hasPendingPreview ? '刷新预览' : '生成预览'
  })
  const previewActionDisabled = computed(() => loadingAction.value !== '' || !draftModel.hasDraftExam)
  const heroMetrics = computed(() => [
    { label: '考试', value: draftModel.hasDraftExam ? `${draftModel.form.examCode} · ${getExamName(draftModel.form.examCode)}` : '未选择' },
    { label: '题型', value: draftModel.isChoice ? '选择题' : draftModel.isBlank ? '填空题' : '主观题' },
    { label: '完成度', value: `${readinessSummary.value.completedCount}/${readinessSummary.value.totalCount}` }
  ])

  function markPreviewFresh() {
    lastPreviewSignature.value = currentPayloadSignature.value
  }

  function applyLoadedResponse(response) {
    preview.value = response
    copySuccess.value = ''
    markPreviewFresh()
  }

  function resetPreview() {
    preview.value = null
    lastPreviewSignature.value = ''
    copySuccess.value = ''
  }

  async function runAction(action) {
    if (!draftModel.hasDraftExam) {
      setMessage('error', '请选择考试')
      return
    }

    clearFeedback()
    copySuccess.value = ''
    loadingAction.value = action

    try {
      const payload = draftModel.buildPayload()
      const response =
        action === 'preview'
          ? await previewQuestionDraft(payload, auth.accessToken.value)
          : action === 'save'
            ? await saveQuestionMarkdown(payload, auth.accessToken.value)
            : await publishQuestionDraft(payload, auth.accessToken.value)

      if (response?.question) {
        draftModel.applyQuestionToForm(response.question)
      }
      applyLoadedResponse(response)
      syncResultItem?.(response)

      if (action === 'publish') {
        emitQuestionBankUpdate({
          affectedYears: [Number(response?.question?.year || payload.year)],
          questionUid: response?.question?.questionUid || '',
          reason: 'admin-authoring-publish'
        })
      }

      const successMessage =
        action === 'save'
          ? '源文件已保存到题库目录。'
          : action === 'publish'
            ? '题目已保存并发布到题库。'
            : response.message || '预览已生成。'

      setMessage('success', successMessage)
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '录题操作失败，请稍后重试')
    } finally {
      loadingAction.value = ''
    }
  }

  async function copyMarkdown() {
    if (!markdownOutput.value) return
    try {
      await navigator.clipboard.writeText(markdownOutput.value)
      copySuccess.value = '导出内容已复制到剪贴板'
    } catch {
      copySuccess.value = '当前环境不支持自动复制'
    }
  }

  return reactive({
    errorText,
    successText,
    loadingAction,
    preview,
    previewQuestion,
    markdownOutput,
    copySuccess,
    previewDirty,
    readinessChecklist,
    readinessSummary,
    canPublish,
    publishStatusText,
    publishDisabledReason,
    previewActionLabel,
    previewActionDisabled,
    heroMetrics,
    runAction,
    runPreviewAction: () => runAction('preview'),
    copyMarkdown,
    applyLoadedResponse,
    resetPreview
  })
}
