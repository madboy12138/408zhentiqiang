import { computed, onBeforeUnmount, onMounted, ref, unref } from 'vue'

export function useSpecialPracticeResponsive({ subjectConfig, currentSubject, mobileBreakpoint = 1024 } = {}) {
  const contentMode = ref('guide')
  const motionDirection = ref('right')
  const isMobileLayout = ref(false)
  const isSidebarOpen = ref(false)

  const panelTransitionName = computed(() => {
    return motionDirection.value === 'left' ? 'panel-slide-left' : 'panel-slide-right'
  })

  function openSidebarDrawer() {
    isSidebarOpen.value = true
  }

  function closeSidebarDrawer() {
    isSidebarOpen.value = false
  }

  function applyResponsiveLayout() {
    isMobileLayout.value = window.innerWidth < mobileBreakpoint
    if (!isMobileLayout.value) {
      isSidebarOpen.value = false
    }
  }

  function showGuide() {
    contentMode.value = 'guide'
  }

  function showPractice() {
    contentMode.value = 'practice'
  }

  function setSubjectMotionDirection(subjectKey) {
    const subjects = unref(subjectConfig) || []
    const currentIndex = subjects.findIndex((subject) => subject.key === unref(currentSubject))
    const nextIndex = subjects.findIndex((subject) => subject.key === subjectKey)
    motionDirection.value = nextIndex < currentIndex ? 'left' : 'right'
  }

  function resetAfterSubjectSwitch() {
    contentMode.value = 'guide'
    isSidebarOpen.value = false
  }

  function focusGuidePanel({ preserveMode = false } = {}) {
    motionDirection.value = 'right'
    if (!preserveMode) {
      contentMode.value = 'guide'
    }
    if (isMobileLayout.value) {
      isSidebarOpen.value = false
    }
  }

  onMounted(() => {
    applyResponsiveLayout()
    window.addEventListener('resize', applyResponsiveLayout)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', applyResponsiveLayout)
  })

  return {
    contentMode,
    isMobileLayout,
    isSidebarOpen,
    panelTransitionName,
    openSidebarDrawer,
    closeSidebarDrawer,
    showGuide,
    showPractice,
    setSubjectMotionDirection,
    resetAfterSubjectSwitch,
    focusGuidePanel
  }
}
