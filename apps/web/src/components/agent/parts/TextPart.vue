<script setup>
defineProps({
  part: {
    type: Object,
    required: true
  }
})
</script>

<template>
  <pre class="text-part">{{ part.text || '...' }}</pre>
</template>

<style scoped>
.text-part {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 0.92rem;
  line-height: 1.65;
  color: #0f172a;
}
</style>
