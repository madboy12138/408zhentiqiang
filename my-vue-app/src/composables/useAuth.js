import { useAuthDialogState } from './auth/useAuthDialogState'
import { useAuthProfileState } from './auth/useAuthProfileState'
import { useAuthRecoveryState } from './auth/useAuthRecoveryState'
import { useAuthSessionState } from './auth/useAuthSessionState'

export function useAuth() {
  const sessionState = useAuthSessionState()
  const dialogState = useAuthDialogState()
  const recoveryState = useAuthRecoveryState()
  const profileState = useAuthProfileState()

  return {
    ...sessionState,
    ...dialogState,
    ...recoveryState,
    ...profileState,
    logout: sessionState.clearSession
  }
}
