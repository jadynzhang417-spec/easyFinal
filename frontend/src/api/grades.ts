import type { GradeItem } from '@/types'

import { apiClient } from './client'

interface ApiGrade {
  id: string
  period_id: string | null
  course_name: string
  credit: number
  regular_score: number | null
  final_score: number | null
  total_score: number
  grade_point: number | null
}

function fromApi(grade: ApiGrade): GradeItem {
  return {
    id: grade.id,
    periodId: grade.period_id,
    courseName: grade.course_name,
    credit: grade.credit,
    regularScore: grade.regular_score,
    finalScore: grade.final_score,
    totalScore: grade.total_score,
    gradePoint: grade.grade_point,
  }
}

export async function fetchGrades(period?: string) {
  const { data } = await apiClient.get<ApiGrade[]>('/grades', { params: { period_id: period } })
  return data.map(fromApi)
}

export async function saveGrade(grade: Omit<GradeItem, 'id'>, id?: string) {
  const payload = {
    course_name: grade.courseName,
    credit: grade.credit,
    regular_score: grade.regularScore,
    final_score: grade.finalScore,
    total_score: grade.totalScore,
    grade_point: grade.gradePoint ?? null,
    period_id: grade.periodId,
  }
  const { data } = id
    ? await apiClient.put<ApiGrade>(`/grades/${id}`, payload)
    : await apiClient.post<ApiGrade>('/grades', payload)
  return fromApi(data)
}

export async function deleteGrade(id: string) {
  await apiClient.delete(`/grades/${id}`)
}
