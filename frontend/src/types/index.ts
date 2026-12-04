export type TaskStatus = 'pending' | 'in_progress' | 'completed' | 'postponed'

export interface StudyTask {
  id: string
  periodId?: string | null
  courseId?: string
  courseName: string
  title: string
  estimatedMinutes: number
  actualMinutes?: number
  plannedDate: string
  status: TaskStatus
  priority: 'high' | 'medium' | 'low'
  source: 'system' | 'manual'
  notes?: string
}

export interface Course {
  id: string
  semesterId?: string | null
  name: string
  credit: number
  examDate: string
  examStartTime: string
  examEndTime: string
  examType: string
  targetScore: number
  masteryLevel: number
  difficulty: '简单' | '一般' | '困难'
  progress: number
  examScope: string
}

export interface GradeItem {
  id: string
  periodId?: string | null
  courseName: string
  credit: number
  regularScore: number | null
  finalScore: number | null
  totalScore: number
  gradePoint?: number | null
}

