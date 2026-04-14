import { reactive } from 'vue'
import { uploadQuestionImage } from '../../../repositories/adminAuthoringRepository'
import { useAdminQuestionDraftMedia } from '../useAdminQuestionDraftMedia'

export function useAuthoringMediaModel({ auth, draftModel, clearFeedback, setMessage }) {
  const mediaState = useAdminQuestionDraftMedia({
    form: draftModel.form,
    uploadImage(file) {
      return uploadQuestionImage(
        {
          examCode: draftModel.form.examCode,
          year: Number(draftModel.form.year),
          questionId: Number(draftModel.form.questionId),
          file
        },
        auth.accessToken.value
      )
    },
    onAuthExpired(message) {
      auth.handleAuthExpired(message)
    },
    clearFeedback,
    setMessage
  })

  return reactive(mediaState)
}
