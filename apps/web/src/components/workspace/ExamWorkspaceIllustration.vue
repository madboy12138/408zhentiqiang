<script setup>
import { computed, getCurrentInstance } from 'vue'

const props = defineProps({
  iconKey: {
    type: String,
    default: 'cpu-core'
  },
  idPrefix: {
    type: String,
    default: 'workspace-art'
  }
})

const instanceUid = String(getCurrentInstance()?.uid || '0')

function normalizeIdToken(value) {
  return String(value || '')
    .trim()
    .replace(/[^a-zA-Z0-9_-]+/g, '-')
}

const gradientId = computed(() => `${normalizeIdToken(props.idPrefix)}-${instanceUid}-gradient`)
</script>

<template>
  <svg v-if="iconKey === 'cpu-core'" viewBox="0 0 160 120" class="exam-workspace-illustration">
    <defs>
      <linearGradient :id="gradientId" x1="12%" x2="88%" y1="18%" y2="86%">
        <stop offset="0%" stop-color="var(--card-illustration-start)" />
        <stop offset="100%" stop-color="var(--card-illustration-end)" />
      </linearGradient>
    </defs>
    <rect
      x="44"
      y="22"
      width="72"
      height="72"
      rx="18"
      fill="rgba(255,255,255,0.82)"
      :stroke="`url(#${gradientId})`"
      stroke-width="5"
    />
    <rect
      x="61"
      y="39"
      width="38"
      height="38"
      rx="11"
      fill="rgba(96,165,250,0.12)"
      :stroke="`url(#${gradientId})`"
      stroke-width="4"
    />
    <path
      d="M54 15v16M72 12v16M88 12v16M106 15v16M54 87v18M72 90v18M88 90v18M106 87v18M36 31h16M36 49h16M36 67h16M36 85h16M108 31h16M108 49h16M108 67h16M108 85h16"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-width="4.2"
    />
    <path
      d="M68 58h24M80 46v24"
      stroke="var(--card-illustration-alt)"
      stroke-linecap="round"
      stroke-width="4.6"
    />
  </svg>

  <svg v-else-if="iconKey === 'finance-graph'" viewBox="0 0 160 120" class="exam-workspace-illustration">
    <defs>
      <linearGradient :id="gradientId" x1="14%" x2="86%" y1="16%" y2="90%">
        <stop offset="0%" stop-color="var(--card-illustration-start)" />
        <stop offset="100%" stop-color="var(--card-illustration-end)" />
      </linearGradient>
    </defs>
    <path
      d="M34 88h92"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-width="5"
    />
    <path
      d="M44 78 66 58l18 12 26-28 18 8"
      fill="none"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="6"
    />
    <circle cx="44" cy="78" r="6" fill="var(--card-illustration-alt)" />
    <circle cx="66" cy="58" r="6" fill="var(--card-illustration-start)" />
    <circle cx="84" cy="70" r="6" fill="var(--card-illustration-alt)" />
    <circle cx="110" cy="42" r="6" fill="var(--card-illustration-end)" />
    <circle cx="128" cy="50" r="6" fill="var(--card-illustration-start)" />
    <path
      d="M113 28h22v22"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="4.8"
    />
  </svg>

  <svg v-else-if="iconKey === 'book-sprout'" viewBox="0 0 160 120" class="exam-workspace-illustration">
    <defs>
      <linearGradient :id="gradientId" x1="14%" x2="86%" y1="16%" y2="90%">
        <stop offset="0%" stop-color="var(--card-illustration-start)" />
        <stop offset="100%" stop-color="var(--card-illustration-end)" />
      </linearGradient>
    </defs>
    <path
      d="M48 88V40c0-8 6-14 14-14h50v52H64c-6.6 0-12 5.4-12 12Z"
      fill="rgba(255,255,255,0.82)"
      :stroke="`url(#${gradientId})`"
      stroke-linejoin="round"
      stroke-width="5"
    />
    <path
      d="M80 26c0-10 9-18 20-18-1 9-6 15-14 19"
      fill="none"
      stroke="var(--card-illustration-alt)"
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="4.8"
    />
    <path
      d="M80 26c0-10-9-18-20-18 1 9 6 15 14 19"
      fill="none"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="4.8"
    />
    <path
      d="M80 26v30"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-width="4.6"
    />
    <path
      d="M64 42h34M64 56h26"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-width="4"
    />
  </svg>

  <svg v-else viewBox="0 0 160 120" class="exam-workspace-illustration">
    <defs>
      <linearGradient :id="gradientId" x1="12%" x2="88%" y1="16%" y2="90%">
        <stop offset="0%" stop-color="var(--card-illustration-start)" />
        <stop offset="100%" stop-color="var(--card-illustration-end)" />
      </linearGradient>
    </defs>
    <circle
      cx="82"
      cy="58"
      r="32"
      fill="rgba(255,255,255,0.82)"
      :stroke="`url(#${gradientId})`"
      stroke-width="5"
    />
    <circle cx="82" cy="58" r="20" fill="none" :stroke="`url(#${gradientId})`" stroke-width="5" />
    <circle cx="82" cy="58" r="8" fill="var(--card-illustration-alt)" />
    <path
      d="M82 58 120 30"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-width="5"
    />
    <path
      d="M112 30h18v18"
      :stroke="`url(#${gradientId})`"
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="4.8"
    />
    <path
      d="M36 88h20M66 88h12M36 74h32"
      stroke="var(--card-illustration-alt)"
      stroke-linecap="round"
      stroke-width="4.8"
    />
  </svg>
</template>

<style scoped>
.exam-workspace-illustration {
  display: block;
  width: 100%;
  height: auto;
}
</style>
