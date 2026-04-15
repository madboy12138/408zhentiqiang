<script setup>
defineProps({
  loading: {
    type: Boolean,
    default: false
  },
  hasItems: {
    type: Boolean,
    default: false
  },
  hasWorkspace: {
    type: Boolean,
    default: false
  },
  errorText: {
    type: String,
    default: ''
  },
  errorTitle: {
    type: String,
    default: '加载失败'
  },
  loadingText: {
    type: String,
    default: '正在加载...'
  },
  retryText: {
    type: String,
    default: '重新获取'
  },
  actionErrorText: {
    type: String,
    default: ''
  },
  actionErrorTone: {
    type: String,
    default: 'error'
  },
  toolbarClass: {
    type: [String, Array, Object],
    default: ''
  },
  stateClass: {
    type: [String, Array, Object],
    default: ''
  },
  emptyClass: {
    type: [String, Array, Object],
    default: ''
  },
  layoutClass: {
    type: [String, Array, Object],
    default: ''
  },
  listClass: {
    type: [String, Array, Object],
    default: ''
  },
  workspaceClass: {
    type: [String, Array, Object],
    default: ''
  },
  actionStateClass: {
    type: [String, Array, Object],
    default: ''
  },
  footerClass: {
    type: [String, Array, Object],
    default: ''
  }
})

defineEmits(['retry'])
</script>

<template>
  <div class="review-workspace-shell">
    <header
      v-if="$slots.toolbar"
      class="review-workspace-shell-toolbar review-workspace-shell-surface"
      :class="toolbarClass"
    >
      <slot name="toolbar" />
    </header>

    <div
      v-if="loading && !hasItems && !hasWorkspace"
      class="review-workspace-shell-state review-workspace-shell-surface"
      :class="stateClass"
    >
      <slot name="loading">{{ loadingText }}</slot>
    </div>
    <div
      v-else-if="errorText"
      class="review-workspace-shell-state review-workspace-shell-state-error review-workspace-shell-surface"
      :class="stateClass"
    >
      <slot name="error">
        <strong>{{ errorTitle }}</strong>
        <p>{{ errorText }}</p>
        <button type="button" class="review-workspace-shell-retry" @click="$emit('retry')">{{ retryText }}</button>
      </slot>
    </div>

    <template v-else>
      <div
        v-if="actionErrorText"
        class="review-workspace-shell-action-state"
        :class="[actionStateClass, `tone-${actionErrorTone}`]"
      >
        {{ actionErrorText }}
      </div>

      <div v-if="hasItems" class="review-workspace-shell-layout" :class="layoutClass">
        <aside class="review-workspace-shell-list review-workspace-shell-surface" :class="listClass">
          <slot name="list" />
        </aside>

        <section
          v-if="hasWorkspace"
          class="review-workspace-shell-workspace review-workspace-shell-surface"
          :class="workspaceClass"
        >
          <slot name="workspace" />
        </section>
      </div>
      <div
        v-else
        class="review-workspace-shell-empty review-workspace-shell-surface"
        :class="emptyClass"
      >
        <slot name="empty" />
      </div>

      <footer v-if="$slots.footer" class="review-workspace-shell-footer" :class="footerClass">
        <slot name="footer" />
      </footer>
    </template>
  </div>
</template>

<style scoped>
.review-workspace-shell {
  display: flex;
  flex-direction: column;
  gap: var(--review-shell-gap, 0.95rem);
  min-height: 0;
  height: 100%;
  flex: 1 1 auto;
}

.review-workspace-shell-surface {
  border: 1px solid var(--review-shell-border, rgba(255, 255, 255, 0.82));
  border-radius: var(--review-shell-radius, 24px);
  background: var(--review-shell-surface-bg, linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.88) 100%));
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 18px 38px rgba(15, 23, 42, 0.055);
  backdrop-filter: blur(var(--review-shell-blur, 18px));
}

.review-workspace-shell-toolbar {
  padding: var(--review-shell-toolbar-padding, 0.84rem 1.02rem 0.88rem);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--review-shell-toolbar-gap, 0.8rem);
  flex-shrink: 0;
  background: var(
    --review-shell-toolbar-bg,
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.22), transparent 28%),
    linear-gradient(135deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 100%)
  );
}

.review-workspace-shell-state,
.review-workspace-shell-empty {
  padding: var(--review-shell-state-padding, 1rem 1.1rem);
  color: var(--review-shell-state-color, #334155);
}

.review-workspace-shell-state-error {
  border-color: var(--review-shell-error-border, rgba(254, 202, 202, 0.92));
  background: var(
    --review-shell-error-bg,
    radial-gradient(circle at top right, rgba(254, 202, 202, 0.24), transparent 28%),
    linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(255, 255, 255, 0.92) 100%)
  );
}

.review-workspace-shell-state p,
.review-workspace-shell-empty p {
  margin: 0.3rem 0 0;
  line-height: 1.65;
  color: var(--review-shell-subtle-text, #475569);
}

.review-workspace-shell-retry {
  border-radius: 999px;
  border: 1px solid var(--review-shell-retry-border, color-mix(in srgb, var(--card-accent) 18%, rgba(255, 255, 255, 0.82) 82%));
  background: var(
    --review-shell-retry-bg,
    linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, color-mix(in srgb, var(--card-accent) 6%, #f8fafc 94%) 100%)
  );
  color: var(--review-shell-retry-color, var(--card-accent-strong, #334155));
  cursor: pointer;
  padding: 0.5rem 0.84rem;
  font-size: 0.82rem;
  font-weight: 800;
  margin-top: 0.75rem;
}

.review-workspace-shell-action-state {
  border-radius: 16px;
  padding: 0.72rem 0.86rem;
  font-size: 0.84rem;
  font-weight: 700;
  flex-shrink: 0;
}

.review-workspace-shell-action-state.tone-error {
  border: 1px solid #fecaca;
  background: linear-gradient(180deg, #fff1f2 0%, #fff7f7 100%);
  color: #b91c1c;
}

.review-workspace-shell-action-state.tone-success {
  border: 1px solid color-mix(in srgb, var(--card-accent) 24%, transparent 76%);
  background: linear-gradient(
    180deg,
    color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%) 0%,
    color-mix(in srgb, var(--card-accent) 8%, #f8fafc 92%) 100%
  );
  color: var(--card-accent-strong, #15803d);
}

.review-workspace-shell-layout {
  display: grid;
  grid-template-columns: var(--review-shell-layout-columns, minmax(280px, 336px) minmax(0, 1.45fr));
  gap: var(--review-shell-layout-gap, 1.08rem);
  min-width: 0;
  min-height: var(--review-shell-layout-min-height, 500px);
  flex: 1 1 0;
  align-items: stretch;
  overflow: hidden;
}

.review-workspace-shell-list {
  padding: var(--review-shell-list-padding, 0.5rem);
  display: flex;
  flex-direction: column;
  gap: var(--review-shell-list-gap, 4px);
  align-content: start;
  align-self: stretch;
  height: 100%;
  min-height: 0;
  max-height: var(--review-shell-list-max-height, none);
  overflow-y: auto;
  overscroll-behavior: contain;
  background: var(
    --review-shell-list-bg,
    radial-gradient(circle at top left, rgba(191, 219, 254, 0.16), transparent 28%),
    linear-gradient(180deg, rgba(248, 250, 252, 0.86) 0%, rgba(241, 245, 249, 0.78) 100%)
  );
}

.review-workspace-shell-workspace {
  display: flex;
  flex-direction: column;
  align-self: stretch;
  position: relative;
  height: 100%;
  min-width: 0;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  background: var(
    --review-shell-workspace-bg,
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.14), transparent 26%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 100%)
  );
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.45) transparent;
}

.review-workspace-shell-list::-webkit-scrollbar,
.review-workspace-shell-workspace::-webkit-scrollbar {
  width: 7px;
  height: 7px;
}

.review-workspace-shell-list::-webkit-scrollbar-track,
.review-workspace-shell-workspace::-webkit-scrollbar-track {
  background: transparent;
}

.review-workspace-shell-list::-webkit-scrollbar-thumb,
.review-workspace-shell-workspace::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.4);
}

.review-workspace-shell-footer {
  margin-top: auto;
  padding-top: var(--review-shell-footer-padding-top, 0.35rem);
  display: flex;
  justify-content: center;
  flex-shrink: 0;
}

@media (max-width: 1100px) {
  .review-workspace-shell-layout {
    grid-template-columns: 1fr;
    gap: var(--review-shell-layout-gap-mobile, 0.9rem);
    min-height: 0;
    height: auto;
    overflow: visible;
  }

  .review-workspace-shell-list,
  .review-workspace-shell-workspace {
    position: static;
    height: auto;
  }

  .review-workspace-shell-list {
    display: flex;
    flex-wrap: nowrap;
    align-items: stretch;
    max-width: 100%;
    max-height: none;
    overflow-x: auto;
    overflow-y: hidden;
    padding: var(--review-shell-list-padding-mobile, 0.35rem 0.1rem 0.55rem);
    gap: var(--review-shell-list-gap-mobile, 0.4rem);
    scroll-snap-type: x proximity;
  }

  .review-workspace-shell-workspace {
    overflow: visible;
  }
}

@media (max-width: 720px) {
  .review-workspace-shell-toolbar,
  .review-workspace-shell-footer {
    flex-direction: column;
    align-items: flex-start;
  }

  .review-workspace-shell-toolbar {
    padding: var(--review-shell-toolbar-padding-mobile, 0.82rem 0.96rem);
  }
}
</style>
