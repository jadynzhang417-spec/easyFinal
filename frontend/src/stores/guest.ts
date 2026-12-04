import { defineStore } from 'pinia'
import { ref } from 'vue'

import type { Course, GradeItem, StudyTask } from '@/types'

export const useGuestStore = defineStore('guest', () => {
  const courses = ref<Course[]>([])
  const grades = ref<GradeItem[]>([])
  const tasks = ref<StudyTask[]>([])
  return { courses, grades, tasks }
})
