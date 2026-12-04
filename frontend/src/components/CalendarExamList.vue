<script setup lang="ts">
import type { Course } from '@/types'
import { examTimeRange } from '@/utils/dates'

defineProps<{ exams: readonly Course[] }>()
</script>

<template>
  <section v-if="exams.length" class="calendar-exam-list">
    <h2>考试安排</h2>
    <ul>
      <li v-for="exam in exams" :key="exam.id">
        <strong>{{ exam.name }}</strong>
        <span>{{ examTimeRange(exam.examStartTime, exam.examEndTime) || '时间待定' }} · {{ exam.examType }}</span>
      </li>
    </ul>
  </section>
</template>
