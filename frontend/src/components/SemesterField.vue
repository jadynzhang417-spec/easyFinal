<script setup lang="ts">
import { useAcademicStore } from '@/stores/academic'

const academic = useAcademicStore()
const semesterId = defineModel<string>({ required: true })
</script>

<template>
  <label>归档到学期
    <select v-model="semesterId">
      <option value="">未归档</option>
      <option v-for="semester in academic.semesters" :key="semester.id" :value="semester.id">{{ semester.label }}</option>
    </select>
  </label>
</template>
