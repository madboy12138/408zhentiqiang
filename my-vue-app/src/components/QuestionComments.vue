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
      <h3 class="comments-title">
        <svg viewBox="0 0 24 24" class="comments-title-icon" fill="none" aria-hidden="true">
          <path
            d="M5 6.5h14a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-7l-4.4 3.3c-.7.5-1.6 0-1.6-.9V17.5H5a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2z"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
          <path d="M8.2 11.2h7.6M8.2 14h5.4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
        </svg>
        <span>讨论区 ({{ comments.length }})</span>
      </h3>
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
  border: 1px solid #d9f2e5;
  border-radius: 14px;
  background: linear-gradient(180deg, #ffffff 0%, #fcfefc 100%);
  box-shadow: 0 10px 22px rgba(22, 163, 74, 0.08);
  display: flex;
  flex-direction: column;
  max-height: 62vh;
  min-height: 420px;
  overflow: hidden;
}

.comments-header {
  padding: 0.86rem 0.95rem 0.74rem;
  border-bottom: 1px solid #e6f6ee;
  background: #f3fbf7;
}

.comments-title {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  margin: 0;
  color: #166534;
  font-size: 0.95rem;
  font-weight: 700;
  letter-spacing: 0.01em;
}

.comments-title-icon {
  width: 16px;
  height: 16px;
  color: #10b981;
}

.comments-scroll-area {
  flex: 1;
  overflow-y: auto;
  padding: 0.9rem 0.95rem 0.95rem;
  background: #f9fcfb;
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
  gap: 1rem;
}

.comment-item {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  border: 1px solid #e7edf5;
  border-radius: 12px;
  background: #ffffff;
  padding: 0.9rem;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.delete-btn {
  border: none;
  background: transparent;
  color: #ef4444;
  font-size: 0.77rem;
  padding: 0;
  cursor: pointer;
}

.delete-btn:hover {
  color: #dc2626;
}

.comment-item:hover {
  background: #f8fafc;
  border-color: #d9e2ef;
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
  margin-bottom: 0.18rem;
}

.user-name {
  color: #374151;
  font-size: 0.88rem;
  font-weight: 600;
}

.meta-dot {
  color: #9ca3af;
}

.meta-time {
  color: #6b7280;
  font-size: 0.77rem;
}

.comment-content {
  margin: 0 0 0.36rem;
  white-space: pre-wrap;
  font-size: 0.86rem;
  line-height: 1.6;
  color: #1f2937;
}

.action-row {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  flex-wrap: wrap;
}

.like-btn,
.reply-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  border-radius: 999px;
  color: #64748b;
  font-size: 0.78rem;
  padding: 0.2rem 0.52rem;
  cursor: pointer;
  transition: color 0.18s ease, border-color 0.18s ease, background-color 0.18s ease;
}

.like-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
}

.like-btn:hover,
.like-btn.liked,
.reply-btn:hover {
  color: #2563eb;
  border-color: #bfdbfe;
  background: #eff6ff;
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
  margin-top: 0.65rem;
  background: #f9fafb;
  border-radius: 10px;
  padding: 0.65rem;
}

.reply-list {
  display: grid;
  gap: 0.55rem;
}

.reply-item {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  padding-left: 0.28rem;
}

.reply-avatar {
  width: 1.85rem;
  height: 1.85rem;
}

.reply-content {
  margin-bottom: 0.28rem;
}

.comment-footer {
  position: sticky;
  bottom: 0;
  z-index: 5;
  background: #ffffff;
  border-top: 1px solid #e6f6ee;
  padding: 0.62rem 0.95rem 0.75rem;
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
}

.footer-avatar {
  width: 40px;
  height: 40px;
}

.footer-compose {
  flex: 1;
  min-width: 0;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #fafafa;
  padding: 0.35rem;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, background-color 0.2s ease;
}

.footer-compose.expanded {
  background: #ffffff;
}

.footer-input {
  flex: 1;
  width: 100%;
  min-height: 40px;
  max-height: 130px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #1e293b;
  font-size: 0.86rem;
  line-height: 1.55;
  padding: 0.35rem 0.45rem;
  resize: vertical;
  outline: none;
  transition: min-height 0.2s ease;
}

.footer-input.expanded {
  min-height: 80px;
}

.footer-compose:focus-within {
  border-color: #22c55e;
  box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.16);
  background: #ffffff;
}

.footer-actions {
  margin-top: 0.25rem;
  display: flex;
  justify-content: flex-end;
}

.send-btn {
  border: none;
  border-radius: 4px;
  padding: 0.3rem 0.62rem;
  color: #ffffff;
  background: #16a34a;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.2s ease;
}

.send-btn:hover {
  background: #15803d;
}

.send-btn:disabled {
  cursor: not-allowed;
  background: #d1d5db;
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
    gap: 1.25rem;
  }

  .comment-item {
    padding: 1rem;
  }
}
</style>
