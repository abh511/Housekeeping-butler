<script setup>
import { onMounted, onUnmounted, ref } from 'vue'

defineProps({ label: { type: String, required: true } })
const emit = defineEmits(['close'])

const panel = ref(null)
const closeOnEscape = (event) => {
  if (event.key === 'Escape') emit('close')
}

onMounted(() => {
  document.addEventListener('keydown', closeOnEscape)
  document.body.style.overflow = 'hidden'
  panel.value.focus()
})
onUnmounted(() => {
  document.removeEventListener('keydown', closeOnEscape)
  document.body.style.overflow = ''
})
</script>

<template>
  <div class="overlay" @click.self="emit('close')">
    <div ref="panel" class="sheet" role="dialog" aria-modal="true" :aria-label="label" tabindex="-1">
      <div class="sheet-header">
        <slot name="header" />
        <button class="close-button" type="button" aria-label="Close" @click="emit('close')">
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
          </svg>
        </button>
      </div>
      <slot />
    </div>
  </div>
</template>
