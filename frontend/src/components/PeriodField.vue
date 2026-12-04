<script setup lang="ts">
import { useAcademicStore } from '@/stores/academic'

const academic = useAcademicStore()
const periodId = defineModel<string>({ required: true })
</script>

<template>
  <label>归档到
    <select v-model="periodId">
      <option value="">未归档</option>
      <optgroup v-for="semester in academic.semesters" :key="semester.key" :label="semester.label">
        <option v-for="period in semester.periods" :key="period.id" :value="period.id">{{ semester.label }} · {{ period.name }}</option>
      </optgroup>
    </select>
  </label>
</template>
