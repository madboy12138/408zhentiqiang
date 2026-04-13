import { computed, reactive } from 'vue'
import {
  createComment,
  deleteComment,
  fetchComments,
  toggleCommentLike
} from '../repositories/commentsRepository'

// 评论 store 以“题目线程”为边界缓存评论树，并负责处理评论发布、
// 点赞乐观更新和删除后的本地树形结构维护。

let commentsStore

function createCommentsStore() {
  const threadsByQuestionKey = reactive({})
  const loadingByQuestionKey = reactive({})
  const postingByQuestionKey = reactive({})
  const mutationErrorByQuestionKey = reactive({})

  function resolveQuestionKey({ examCode = '', questionUid = '' } = {}) {
    const normalizedQuestionUid = String(questionUid || '').trim()
    const normalizedExamCode = String(examCode || '').trim()
    if (!normalizedQuestionUid) return ''
    return normalizedExamCode ? `${normalizedExamCode}:${normalizedQuestionUid}` : normalizedQuestionUid
  }

  function requireQuestionKey(context = {}) {
    const questionKey = resolveQuestionKey(context)
    if (!questionKey) {
      throw new Error('缺少 questionUid，无法定位评论线程')
    }
    return questionKey
  }

  function ensureThread(questionKey) {
    if (!threadsByQuestionKey[questionKey]) {
      threadsByQuestionKey[questionKey] = []
    }
    return threadsByQuestionKey[questionKey]
  }

  function setMutationError(questionKey, message = '') {
    mutationErrorByQuestionKey[questionKey] = String(message || '')
  }

  function findCommentRecord(questionKey, commentId, parentId = null) {
    // 统一处理主评论和回复的定位逻辑，后续点赞/删除都复用这层寻址结果。
    const thread = ensureThread(questionKey)
    if (parentId === null || parentId === undefined) {
      const parentIndex = thread.findIndex((item) => item.id === commentId)
      if (parentIndex < 0) return null
      return {
        thread,
        parent: null,
        comment: thread[parentIndex],
        index: parentIndex
      }
    }

    const parent = thread.find((item) => item.id === parentId)
    if (!parent || !Array.isArray(parent.replies)) return null
    const replyIndex = parent.replies.findIndex((item) => item.id === commentId)
    if (replyIndex < 0) return null
    return {
      thread,
      parent,
      comment: parent.replies[replyIndex],
      index: replyIndex
    }
  }

  async function load(context = {}) {
    const questionKey = requireQuestionKey(context)
    loadingByQuestionKey[questionKey] = true
    setMutationError(questionKey, '')

    try {
      const items = await fetchComments(context)
      threadsByQuestionKey[questionKey] = Array.isArray(items) ? items : []
      return threadsByQuestionKey[questionKey]
    } catch (error) {
      threadsByQuestionKey[questionKey] = []
      setMutationError(questionKey, error?.message || '评论加载失败')
      throw error
    } finally {
      loadingByQuestionKey[questionKey] = false
    }
  }

  async function create(context = {}) {
    const questionKey = requireQuestionKey(context)
    postingByQuestionKey[questionKey] = true
    setMutationError(questionKey, '')

    try {
      const created = await createComment(context)
      const thread = ensureThread(questionKey)
      // 本地线程树要和后端返回结构保持一致：顶层评论放在线程头部，
      // 回复则挂到对应父评论的 replies 下。
      if (context.parentId) {
        const parent = thread.find((item) => item.id === context.parentId)
        if (parent) {
          if (!Array.isArray(parent.replies)) {
            parent.replies = []
          }
          parent.replies.push(created)
        }
      } else {
        thread.unshift({
          ...created,
          replies: Array.isArray(created?.replies) ? created.replies : []
        })
      }
      return created
    } catch (error) {
      setMutationError(questionKey, error?.message || '评论提交失败，请稍后重试')
      throw error
    } finally {
      postingByQuestionKey[questionKey] = false
    }
  }

  async function toggleLike(context = {}, { commentId, parentId = null } = {}) {
    const questionKey = requireQuestionKey(context)
    setMutationError(questionKey, '')

    const record = findCommentRecord(questionKey, commentId, parentId)
    if (!record?.comment) {
      throw new Error('评论不存在')
    }

    const previousState = {
      likes: Number(record.comment.likes || 0),
      isLiked: Boolean(record.comment.isLiked)
    }

    // 点赞先做乐观切换，失败再恢复，保证交互反馈和列表位置都足够稳定。
    record.comment.isLiked = !previousState.isLiked
    record.comment.likes = previousState.isLiked
      ? Math.max(0, previousState.likes - 1)
      : previousState.likes + 1

    try {
      const payload = await toggleCommentLike(commentId)
      record.comment.isLiked = Boolean(payload?.isLiked)
      record.comment.likes = Number(payload?.likes || 0)
      return payload
    } catch (error) {
      record.comment.isLiked = previousState.isLiked
      record.comment.likes = previousState.likes
      setMutationError(questionKey, error?.message || '点赞失败，请稍后重试')
      throw error
    }
  }

  async function remove(context = {}, { commentId, parentId = null } = {}) {
    const questionKey = requireQuestionKey(context)
    setMutationError(questionKey, '')

    const record = findCommentRecord(questionKey, commentId, parentId)
    if (!record) {
      throw new Error('评论不存在')
    }

    await deleteComment(commentId)
    if (record.parent) {
      record.parent.replies.splice(record.index, 1)
    } else {
      record.thread.splice(record.index, 1)
    }
  }

  function commentsFor(context = {}) {
    const questionKey = resolveQuestionKey(context)
    return computed(() => threadsByQuestionKey[questionKey] || [])
  }

  function loadingFor(context = {}) {
    const questionKey = resolveQuestionKey(context)
    return computed(() => Boolean(loadingByQuestionKey[questionKey] || postingByQuestionKey[questionKey]))
  }

  function mutationErrorFor(context = {}) {
    const questionKey = resolveQuestionKey(context)
    return computed(() => mutationErrorByQuestionKey[questionKey] || '')
  }

  return {
    threadsByQuestionKey,
    loadingByQuestionKey,
    postingByQuestionKey,
    mutationErrorByQuestionKey,
    resolveQuestionKey,
    load,
    create,
    toggleLike,
    remove,
    commentsFor,
    loadingFor,
    mutationErrorFor
  }
}

export function useCommentsStore() {
  if (!commentsStore) {
    commentsStore = createCommentsStore()
  }

  return commentsStore
}
