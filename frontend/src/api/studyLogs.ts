import { apiClient } from './client'

export interface StudyLogInput {
  actual_minutes: number
  content: string
  reflection: string
}

interface StudyLog extends StudyLogInput {
  study_date: string
}

export async function fetchStudyLog(date: string, period: string) {
  const { data } = await apiClient.get<StudyLog | null>(`/study-logs/${date}`, { params: { period_id: period } })
  return data
}

export async function saveStudyLog(date: string, input: StudyLogInput, period: string) {
  const { data } = await apiClient.put<StudyLog>(`/study-logs/${date}`, input, { params: { period_id: period } })
  return data
}
