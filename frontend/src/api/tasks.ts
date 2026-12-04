import type { StudyTask } from '@/types'

import { apiClient } from './client'

interface ApiTask {
  id: string
  period_id: string | null
  course_id: string | null
  title: string
  planned_date: string
  estimated_minutes: number
  actual_minutes: number
  priority: StudyTask['priority']
  status: StudyTask['status']
  source: StudyTask['source']
  notes: string
}

function fromApi(task: ApiTask): StudyTask {
  return {
    id: task.id,
    periodId: task.period_id,
    courseId: task.course_id ?? undefined,
    courseName: task.course_id ? '原关联课程' : '未关联课程',
    title: task.title,
    plannedDate: task.planned_date,
    estimatedMinutes: task.estimated_minutes,
    actualMinutes: task.actual_minutes,
    priority: task.priority,
    status: task.status,
    source: task.source,
    notes: task.notes,
  }
}

export async function fetchTasks(range?: { start_date: string; end_date: string }, period?: string) {
  const response = await apiClient.get<ApiTask[]>('/tasks', {
    params: { ...range, period_id: period },
  })
  return response.data.map(fromApi)
}

export async function updateTaskStatus(taskId: string, status: StudyTask['status']) {
  const response = await apiClient.patch<ApiTask>(`/tasks/${taskId}`, { status })
  return fromApi(response.data)
}

type TaskDetails = Pick<StudyTask, 'title' | 'plannedDate' | 'estimatedMinutes' | 'courseId' | 'notes' | 'periodId'>

function toApi(task: TaskDetails) {
  return {
    title: task.title,
    planned_date: task.plannedDate,
    estimated_minutes: task.estimatedMinutes,
    course_id: task.courseId || null,
    notes: task.notes ?? '',
    period_id: task.periodId,
  }
}

export async function createTask(task: TaskDetails) {
  const response = await apiClient.post<ApiTask>('/tasks', toApi(task))
  return fromApi(response.data)
}

export async function updateTask(taskId: string, task: TaskDetails) {
  const response = await apiClient.patch<ApiTask>(`/tasks/${taskId}`, toApi(task))
  return fromApi(response.data)
}

export async function deleteTask(taskId: string) {
  await apiClient.delete(`/tasks/${taskId}`)
}

