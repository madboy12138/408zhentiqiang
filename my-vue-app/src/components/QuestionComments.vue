<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { createComment, deleteComment, fetchComments, toggleCommentLike } from '../services/commentsApi'

const props = defineProps({
  questionUid: {
    type: String,
    default: ''
  },
  questionId: {
    type: [String, Number],
    required: true
  },
  currentUserName: {
    type: String,
    default: ''
  },
  currentUserAvatar: {
    type: String,
    default: ''
  }
})

const comments = ref([])
const draft = ref('')
const replyTarget = ref(null)
const footerInputRef = ref(null)
const inputFocused = ref(false)
const toastVisible = ref(false)
const toastText = ref('')
const loading = ref(false)
const deleteConfirmOpen = ref(false)
const deleteLoading = ref(false)
const deleteTarget = ref(null)
let toastTimer = null

const currentUser = computed(() => {
  const username = props.currentUserName || '当前用户'
  const defaultAvatar = `https://api.dicebear.com/7.x/thumbs/svg?seed=${encodeURIComponent(username)}`
  return {
    username,
    avatar: props.currentUserAvatar || defaultAvatar
  }
})

const inputPlaceholder = computed(() => {
  if (!replyTarget.value) return '写下你的想法...'
  return `回复 @${replyTarget.value.name}...`
})

const canSend = computed(() => draft.value.trim().length > 0)
const isInputExpanded = computed(() => inputFocused.value || canSend.value)

function showToast(message) {
  toastText.value = message
  toastVisible.value = true
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toastVisible.value = false
    toastTimer = null
  }, 1600)
}

async function toggleLike(comment) {
  const previousState = {
    likes: Number(comment.likes || 0),
    isLiked: Boolean(comment.isLiked)
  }

  comment.isLiked = !previousState.isLiked
  comment.likes = previousState.isLiked
    ? Math.max(0, previousState.likes - 1)
    : previousState.likes + 1

  try {
    const payload = await toggleCommentLike(comment.id)
    comment.isLiked = Boolean(payload?.isLiked)
    comment.likes = Number(payload?.likes || 0)
  } catch (error) {
    comment.isLiked = previousState.isLiked
    comment.likes = previousState.likes
    showToast(error?.message || '点赞失败，请稍后重试')
  }
}

function removeParentCommentById(commentId) {
  comments.value = comments.value.filter((item) => item.id !== commentId)
}

function removeReplyById(parentId, replyId) {
  const parent = comments.value.find((item) => item.id === parentId)
  if (!parent || !Array.isArray(parent.replies)) return
  parent.replies = parent.replies.filter((reply) => reply.id !== replyId)
}

function requestDeleteComment(comment, parentId = null) {
  if (!comment?.id) return
  deleteTarget.value = {
    id: comment.id,
    parentId
  }
  deleteConfirmOpen.value = true
}

function closeDeleteConfirm(force = false) {
  if (deleteLoading.value && !force) return
  deleteConfirmOpen.value = false
  deleteTarget.value = null
}

async function confirmDeleteComment() {
  if (!deleteTarget.value?.id) return
  deleteLoading.value = true

  try {
    await deleteComment(deleteTarget.value.id)
    if (deleteTarget.value.parentId === null) {
      removeParentCommentById(deleteTarget.value.id)
    } else {
      removeReplyById(deleteTarget.value.parentId, deleteTarget.value.id)
    }
    closeDeleteConfirm(true)
    showToast('评论已删除')
  } catch (error) {
    showToast(error?.message || '删除失败，请稍后重试')
  } finally {
    deleteLoading.value = false
  }
}

function setReplyTarget(comment) {
  replyTarget.value = {
    id: comment.id,
    name: comment.username
  }
  nextTick(() => {
    footerInputRef.value?.focus()
  })
}

function clearReplyTarget() {
  replyTarget.value = null
}

function handleInputFocus() {
  inputFocused.value = true
}

function handleInputBlur() {
  inputFocused.value = false
}

function findParentCommentByTargetId(targetId) {
  return comments.value.find((parent) => parent.id === targetId) || null
}

async function sendComment() {
  const content = draft.value.trim()
  if (!content) return

  if (!replyTarget.value) {
    try {
      const created = await createComment({
        questionUid: props.questionUid,
        questionId: props.questionId,
        content,
        parentId: null
      })
      comments.value.unshift({
        ...created,
        replies: Array.isArray(created?.replies) ? created.replies : []
      })
      draft.value = ''
      showToast('评论已发布')
    } catch (error) {
      showToast(error?.message || '评论发布失败，请稍后重试')
    }
    return
  }

  const parent = findParentCommentByTargetId(replyTarget.value.id)
  if (!parent) {
    clearReplyTarget()
    showToast('回复目标不存在')
    return
  }

  try {
    const createdReply = await createComment({
      questionUid: props.questionUid,
      questionId: props.questionId,
      content,
      parentId: parent.id
    })

    if (!Array.isArray(parent.replies)) {
      parent.replies = []
    }
    parent.replies.push(createdReply)

    draft.value = ''
    clearReplyTarget()
    showToast('回复已发送')
  } catch (error) {
    showToast(error?.message || '回复失败，请稍后重试')
  }
}

async function loadComments() {
  loading.value = true
  try {
    comments.value = await fetchComments({
      questionUid: props.questionUid,
      questionId: props.questionId
    })
  } catch (error) {
    comments.value = []
    showToast(error?.message || '评论加载失败')
  } finally {
    loading.value = false
  }
}

watch(
  () => [props.questionUid, props.questionId],
  () => {
    loadComments()
    draft.value = ''
    clearReplyTarget()
  },
  { immediate: true }
)
</script>

<template>
  <section class="comments-card">
    <header class="comments-header">
      <h3 class="comments-title">讨论 ({{ comments.length }})</h3>
    </header>

    <div class="comments-scroll-area">
      <ul class="comment-list">
        <li v-for="comment in comments" :key="comment.id" class="comment-item">
          <img :src="comment.avatar" :alt="`${comment.username} 头像`" class="avatar" />

          <div class="comment-main">
            <div class="meta-row">
              <span class="user-name">{{ comment.username }}</span>
              <span class="meta-dot">·</span>
              <span class="meta-time">{{ comment.time }}</span>
            </div>

            <p class="comment-content">{{ comment.content }}</p>

            <div class="action-row">
              <button type="button" class="like-btn" :class="{ liked: comment.isLiked }" @click="toggleLike(comment)">
                <svg viewBox="0 0 24 24" class="like-icon" fill="none" aria-hidden="true">
                  <path
                    d="M2 21h4V9H2v12zm20-11c0-1.1-.9-2-2-2h-6.3l.95-4.57.03-.32c0-.41-.17-.79-.44-1.06L13.17 1 6.59 7.59C6.22 7.95 6 8.45 6 9v10c0 1.1.9 2 2 2h9c.82 0 1.53-.5 1.84-1.22l3.02-7.05c.09-.23.14-.47.14-.73v-2z"
                  />
                </svg>
                <span>点赞</span>
                <span>{{ comment.likes }}</span>
              </button>
              <button type="button" class="reply-btn" @click="setReplyTarget(comment)">回复</button>
              <button
                v-if="comment.isOwner"
                type="button"
                class="delete-btn"
                @click="requestDeleteComment(comment)"
              >
                删除
              </button>
            </div>

            <div v-if="comment.replies?.length" class="reply-wrap">
              <ul class="reply-list">
                <li v-for="reply in comment.replies" :key="reply.id" class="reply-item">
                  <img :src="reply.avatar" :alt="`${reply.username} 头像`" class="avatar reply-avatar" />

                  <div class="reply-main">
                    <div class="meta-row">
                      <span class="user-name">{{ reply.username }}</span>
                      <span class="meta-dot">·</span>
                      <span class="meta-time">{{ reply.time }}</span>
                    </div>

                    <p class="comment-content reply-content">{{ reply.content }}</p>

                    <div class="action-row">
                      <button
                        type="button"
                        class="like-btn"
                        :class="{ liked: reply.isLiked }"
                        @click="toggleLike(reply)"
                      >
                        <svg viewBox="0 0 24 24" class="like-icon" fill="none" aria-hidden="true">
                          <path
                            d="M2 21h4V9H2v12zm20-11c0-1.1-.9-2-2-2h-6.3l.95-4.57.03-.32c0-.41-.17-.79-.44-1.06L13.17 1 6.59 7.59C6.22 7.95 6 8.45 6 9v10c0 1.1.9 2 2 2h9c.82 0 1.53-.5 1.84-1.22l3.02-7.05c.09-.23.14-.47.14-.73v-2z"
                          />
                        </svg>
                        <span>点赞</span>
                        <span>{{ reply.likes }}</span>
                      </button>
                      <button
                        v-if="reply.isOwner"
                        type="button"
                        class="delete-btn"
                        @click="requestDeleteComment(reply, comment.id)"
                      >
                        删除
                      </button>
                    </div>
                  </div>
                </li>
              </ul>
            </div>
          </div>
        </li>
      </ul>
    </div>

    <footer class="comment-footer">
      <Transition name="reply-tag">
        <div v-if="replyTarget" class="reply-tag">
          <span>正在回复：@{{ replyTarget.name }}</span>
          <button type="button" class="reply-tag-close" @click="clearReplyTarget" aria-label="取消回复">×</button>
        </div>
      </Transition>

      <div class="footer-row">
        <img :src="currentUser.avatar" :alt="`${currentUser.username} 头像`" class="avatar footer-avatar" />

        <div class="footer-compose" :class="{ expanded: isInputExpanded }">
        <textarea
          ref="footerInputRef"
          v-model="draft"
          rows="1"
          :placeholder="inputPlaceholder"
          class="footer-input"
          :class="{ expanded: isInputExpanded }"
          @focus="handleInputFocus"
          @blur="handleInputBlur"
        ></textarea>

          <div class="footer-actions">
            <button type="button" class="send-btn" :disabled="!canSend" @click="sendComment">发送</button>
          </div>
        </div>
      </div>
    </footer>

    <Transition name="comment-toast">
      <div v-if="toastVisible" class="toast" role="status" aria-live="polite">
        {{ toastText }}
      </div>
    </Transition>

    <Transition name="delete-confirm-fade">
      <div v-if="deleteConfirmOpen" class="delete-confirm-mask" @click="closeDeleteConfirm"></div>
    </Transition>

    <Transition name="delete-confirm-pop">
      <section
        v-if="deleteConfirmOpen"
        class="delete-confirm-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="删除评论确认"
      >
        <h4>确认删除这条评论？</h4>
        <p>删除后无法恢复。</p>
        <div class="delete-confirm-actions">
          <button type="button" class="confirm-cancel-btn" :disabled="deleteLoading" @click="closeDeleteConfirm">取消</button>
          <button type="button" class="confirm-delete-btn" :disabled="deleteLoading" @click="confirmDeleteComment">
            {{ deleteLoading ? '删除中...' : '确认删除' }}
          </button>
        </div>
      </section>
    </Transition>
  </section>
</template>

<style scoped>
.comments-card {
  width: 100%;
  margin-top: 1.05rem;
  border-top: 1px solid #f1f5f9;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  display: flex;
  flex-direction: column;
  max-height: 62vh;
  min-height: 420px;
  overflow: hidden;
}

.comments-header {
  padding: 0.9rem 0 0.75rem;
  border-bottom: 1px solid #f1f5f9;
  background: transparent;
}

.comments-title {
  margin: 0;
  color: #334155;
  font-size: 0.92rem;
  font-weight: 700;
  letter-spacing: 0.01em;
}

.comments-scroll-area {
  flex: 1;
  overflow-y: auto;
  padding: 0.2rem 0 1rem;
  background: transparent;
  scrollbar-width: thin;
  scrollbar-color: transparent transparent;
}

.comments-scroll-area::-webkit-scrollbar {
  width: 8px;
}

.comments-scroll-area::-webkit-scrollbar-track {
  background: transparent;
  border-radius: 999px;
}

.comments-scroll-area::-webkit-scrollbar-thumb {
  background: transparent;
  border-radius: 999px;
  border: 2px solid transparent;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.comments-scroll-area:hover {
  scrollbar-color: #cbd5e1 #f8fafc;
}

.comments-scroll-area:hover::-webkit-scrollbar-track {
  background: #f8fafc;
}

.comments-scroll-area:hover::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-color: #f8fafc;
}

.comments-scroll-area::-webkit-scrollbar-thumb:hover {
  background: #94a3b8;
}

.comment-list,
.reply-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.comment-list {
  display: grid;
  gap: 0;
}

.comment-item {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  border-bottom: 1px solid #f1f5f9;
  background: transparent;
  padding: 0.95rem 0;
  transition: background-color 0.2s ease;
}

.delete-btn {
  border: none;
  background: transparent;
  color: #64748b;
  font-size: 0.77rem;
  padding: 0;
  cursor: pointer;
  transition: color 0.2s ease;
}

.delete-btn:hover {
  color: #ef4444;
}

.comment-item:hover {
  background: rgba(248, 250, 252, 0.58);
}

.comment-main,
.reply-main {
  flex: 1;
  min-width: 0;
}

.avatar {
  width: 2.1rem;
  height: 2.1rem;
  border-radius: 9999px;
  border: 1px solid #e2e8f0;
  object-fit: cover;
  background: #f1f5f9;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
  flex-shrink: 0;
  flex-grow: 0;
}

.meta-row {
  display: flex;
  align-items: center;
  gap: 0.36rem;
  margin-bottom: 0.3rem;
}

.user-name {
  color: #334155;
  font-size: 0.88rem;
  font-weight: 500;
}

.meta-dot {
  color: #cbd5e1;
}

.meta-time {
  color: #94a3b8;
  font-size: 12px;
}

.comment-content {
  margin: 0;
  padding: 0 0 0.6rem;
  white-space: pre-wrap;
  font-size: 0.86rem;
  line-height: 1.5;
  color: #475569;
}

.action-row {
  display: flex;
  align-items: center;
  gap: 1rem;
  flex-wrap: wrap;
}

.like-btn,
.reply-btn {
  border: none;
  background: transparent;
  color: #64748b;
  font-size: 0.78rem;
  padding: 0;
  cursor: pointer;
  transition: color 0.2s ease;
}

.like-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
}

.like-btn:hover,
.like-btn.liked,
.reply-btn:hover {
  color: #3b82f6;
}

.like-icon {
  width: 0.9rem;
  height: 0.9rem;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.reply-wrap {
  margin-top: 0.8rem;
  padding-left: 0.85rem;
  border-left: 2px solid #f1f5f9;
}

.reply-list {
  display: grid;
  gap: 0;
}

.reply-item {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  padding: 0.8rem 0 0.2rem 0.2rem;
  border-bottom: 1px solid #f8fafc;
}

.reply-avatar {
  width: 1.85rem;
  height: 1.85rem;
}

.reply-content {
  padding-bottom: 0.5rem;
}

.comment-footer {
  position: sticky;
  bottom: 0;
  z-index: 5;
  background: #ffffff;
  border-top: 1px solid #f1f5f9;
  padding: 0.78rem 0 0;
}

.reply-tag {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.46rem;
  border-radius: 8px;
  padding: 0.35rem 0.52rem;
  background: #eff6ff;
  color: #2563eb;
  font-size: 0.78rem;
  line-height: 1.2;
}

.reply-tag-close {
  border: none;
  background: transparent;
  color: #2563eb;
  font-size: 1rem;
  line-height: 1;
  cursor: pointer;
  padding: 0;
}

.footer-row {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  padding: 0.78rem;
  border-radius: 14px;
  background: #f8fafc;
}

.footer-avatar {
  width: 40px;
  height: 40px;
}

.footer-compose {
  flex: 1;
  min-width: 0;
  border: none;
  border-radius: 14px;
  background: transparent;
  padding: 0.22rem;
  transition: box-shadow 0.2s ease, background-color 0.2s ease;
}

.footer-compose.expanded {
  background: rgba(255, 255, 255, 0.52);
}

.footer-input {
  flex: 1;
  width: 100%;
  min-height: 40px;
  max-height: 130px;
  border: none;
  border-radius: 12px;
  background: transparent;
  color: #1e293b;
  font-size: 0.86rem;
  line-height: 1.55;
  padding: 0.5rem 0.6rem;
  resize: vertical;
  outline: none;
  box-shadow: none;
  transition: min-height 0.2s ease, box-shadow 0.2s ease, background-color 0.2s ease;
}

.footer-input.expanded {
  min-height: 80px;
}

.footer-compose:focus-within {
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.12);
}

.footer-compose:focus-within .footer-input {
  background: #ffffff;
}

.footer-actions {
  margin-top: 0.4rem;
  display: flex;
  justify-content: flex-end;
}

.send-btn {
  border: none;
  border-radius: 10px;
  padding: 0.42rem 0.82rem;
  color: #ffffff;
  background: #3b82f6;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  box-shadow: 0 10px 18px rgba(59, 130, 246, 0.18);
  transition: background-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.send-btn:hover {
  background: #2563eb;
  box-shadow: 0 12px 22px rgba(37, 99, 235, 0.24);
  transform: translateY(-1px);
}

.send-btn:disabled {
  cursor: not-allowed;
  background: #d1d5db;
  box-shadow: none;
  transform: none;
}

.toast {
  position: fixed;
  right: 1.5rem;
  bottom: 1.5rem;
  z-index: 50;
  pointer-events: none;
  border-radius: 7px;
  background: rgba(15, 23, 42, 0.92);
  color: #ffffff;
  font-size: 0.82rem;
  padding: 0.4rem 0.62rem;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.2);
}

.comment-toast-enter-active,
.comment-toast-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.comment-toast-enter-from,
.comment-toast-leave-to {
  opacity: 0;
  transform: translateY(6px);
}

.reply-tag-enter-active,
.reply-tag-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.reply-tag-enter-from,
.reply-tag-leave-to {
  opacity: 0;
  transform: translateY(4px);
}

.delete-confirm-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.35);
  z-index: 60;
}

.delete-confirm-dialog {
  position: fixed;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: min(88vw, 320px);
  border-radius: 12px;
  border: 1px solid #dbe3ee;
  background: #ffffff;
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.2);
  padding: 0.85rem 0.9rem;
  z-index: 61;
}

.delete-confirm-dialog h4 {
  margin: 0;
  font-size: 0.93rem;
  color: #1f2937;
}

.delete-confirm-dialog p {
  margin: 0.32rem 0 0;
  font-size: 0.8rem;
  color: #64748b;
}

.delete-confirm-actions {
  margin-top: 0.78rem;
  display: flex;
  justify-content: flex-end;
  gap: 0.45rem;
}

.confirm-cancel-btn,
.confirm-delete-btn {
  border: 1px solid transparent;
  border-radius: 8px;
  height: 1.9rem;
  padding: 0 0.65rem;
  font-size: 0.78rem;
  cursor: pointer;
}

.confirm-cancel-btn {
  background: #f8fafc;
  border-color: #dbe3ee;
  color: #475569;
}

.confirm-delete-btn {
  background: #ef4444;
  color: #ffffff;
}

.confirm-cancel-btn:disabled,
.confirm-delete-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.delete-confirm-fade-enter-active,
.delete-confirm-fade-leave-active {
  transition: opacity 0.2s ease;
}

.delete-confirm-fade-enter-from,
.delete-confirm-fade-leave-to {
  opacity: 0;
}

.delete-confirm-pop-enter-active,
.delete-confirm-pop-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.delete-confirm-pop-enter-from,
.delete-confirm-pop-leave-to {
  opacity: 0;
  transform: translate(-50%, -46%);
}

@media (min-width: 768px) {
  .comment-list {
    gap: 0;
  }

  .comment-item {
    padding: 1rem 0;
  }
}
</style>
