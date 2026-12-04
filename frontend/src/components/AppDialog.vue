<script setup lang="ts">
import { ref, watchPostEffect } from 'vue'

defineProps<{ title: string; busy?: boolean }>()
const open = defineModel<boolean>({ required: true })
const dialog = ref<HTMLDialogElement | null>(null)

watchPostEffect(() => {
  const element = dialog.value
  if (!element) return
  if (open.value && !element.open) element.showModal()
  else if (!open.value && element.open) element.close()
})
</script>

<template>
  <dialog
    ref="dialog"
    class="app-dialog"
    :aria-label="title"
    @cancel.prevent="!busy && (open = false)"
  >
    <h2>{{ title }}</h2>
    <slot v-if="open" />
  </dialog>
</template>
