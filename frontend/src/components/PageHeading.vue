<script setup lang="ts">
defineProps<{
  title: string
  description?: string
}>()
</script>

<template>
  <header class="page-heading">
    <div>
      <p v-if="description" class="page-description">{{ description }}</p>
      <h1>{{ title }}</h1>
    </div>
    <div v-if="$slots.actions" class="page-actions">
      <slot name="actions" />
    </div>
  </header>
</template>

