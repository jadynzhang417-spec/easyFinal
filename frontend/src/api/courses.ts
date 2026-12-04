import type { Course } from '@/types'

import { apiClient } from './client'

interface ApiCourse {
  id: string
  semester_id: string | null
  name: string
  credit: number
  exam_date: string | null
  exam_start_time: string | null
  exam_end_time: string | null
  exam_type: string
  target_score: number
  mastery_level: number
  difficulty: Course['difficulty']
  progress: number
  exam_scope: string
}

function fromApi(course: ApiCourse): Course {
  return {
    id: course.id,
    semesterId: course.semester_id,
    name: course.name,
    credit: course.credit,
    examDate: course.exam_date ?? '',
    examStartTime: course.exam_start_time?.slice(0, 5) ?? '',
    examEndTime: course.exam_end_time?.slice(0, 5) ?? '',
    examType: course.exam_type,
    targetScore: course.target_score,
    masteryLevel: course.mastery_level,
    difficulty: course.difficulty,
    progress: course.progress,
    examScope: course.exam_scope,
  }
}

export async function fetchCourses(semesterId: string | null) {
  const response = await apiClient.get<ApiCourse[]>('/courses', { params: { semester_id: semesterId } })
  return response.data.map(fromApi)
}

type CourseInput = Omit<Course, 'id' | 'progress'>

function toApi(course: CourseInput) {
  return {
    name: course.name,
    semester_id: course.semesterId,
    credit: course.credit,
    exam_date: course.examDate || null,
    exam_start_time: course.examStartTime || null,
    exam_end_time: course.examEndTime || null,
    exam_type: course.examType,
    target_score: course.targetScore,
    mastery_level: course.masteryLevel,
    difficulty: course.difficulty,
    exam_scope: course.examScope,
  }
}

export async function createCourse(course: CourseInput) {
  const response = await apiClient.post<ApiCourse>('/courses', toApi(course))
  return fromApi(response.data)
}

export async function updateCourse(id: string, course: CourseInput) {
  const response = await apiClient.patch<ApiCourse>(`/courses/${id}`, toApi(course))
  return fromApi(response.data)
}

export async function deleteCourse(id: string) {
  await apiClient.delete(`/courses/${id}`)
}

