<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import 'mathlive'
import 'mathlive/static.css'

const props = defineProps({
  modelValue: {
    type: String,
    default: ''
  },
  disabled: {
    type: Boolean,
    default: false
  },
  placeholder: {
    type: String,
    default: '请输入公式答案'
  },
  ariaLabel: {
    type: String,
    default: '公式输入框'
  }
})

const emit = defineEmits(['update:modelValue'])

const mathfieldRef = ref(null)

function applyElementState() {
  const element = mathfieldRef.value
  if (!element) return
  if (element.value !== String(props.modelValue || '')) {
    element.value = String(props.modelValue || '')
  }
  element.readOnly = Boolean(props.disabled)
  element.placeholder = String(props.placeholder || '')
  element.setOptions?.({
    virtualKeyboardMode: 'manual',
    smartMode: false,
    smartFence: false
  })
}

function handleInput() {
  emit('update:modelValue', String(mathfieldRef.value?.value || ''))
}

onMounted(() => {
  applyElementState()
  mathfieldRef.value?.addEventListener('input', handleInput)
})

onBeforeUnmount(() => {
  mathfieldRef.value?.removeEventListener('input', handleInput)
})

watch(
  () => [props.modelValue, props.disabled, props.placeholder],
  () => {
    applyElementState()
  }
)
</script>

<template>
  <math-field
    ref="mathfieldRef"
    class="formula-input"
    :aria-label="ariaLabel"
  ></math-field>
</template>

<style scoped>
.formula-input {
  width: 100%;
  min-height: 56px;
  border: 1px solid rgba(226, 232, 240, 0.88);
  border-radius: 8px;
  padding: 0.7rem 0.8rem;
  background: rgba(255, 255, 255, 0.96);
  color: #0f172a;
  font-size: 1rem;
  line-height: 1.5;
}

.formula-input:focus-within {
  border-color: #60a5fa;
  box-shadow: 0 0 0 4px rgba(96, 165, 250, 0.14);
}
</style>
