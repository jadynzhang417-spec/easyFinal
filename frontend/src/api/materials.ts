import { apiClient } from './client'

export type MaterialStatus = 'uploading' | 'queued' | 'processing' | 'completed' | 'failed'

export interface Material {
  id: string
  semester_id: string | null
  course_id: string | null
  original_name: string
  extension: string
  content_type: string
  size_bytes: number
  status: MaterialStatus
  error_message: string
  created_at: string
  processed_at: string | null
}

export interface NoteSection {
  title: string
  content: string[]
  source: string
}

export interface GeneratedNote {
  id: string
  material_id: string
  title: string
  summary: string
  generator: string
  created_at: string
  content: {
    title: string
    summary: string
    sections: NoteSection[]
    review_checklist: string[]
  }
}

export async function fetchMaterials(semesterId: string | null) {
  const response = await apiClient.get<Material[]>('/materials', { params: { semester_id: semesterId } })
  return response.data
}

export async function uploadMaterial(file: File, semesterId: string | null, courseId?: string) {
  const body = new FormData()
  body.append('file', file)
  if (semesterId) body.append('semester_id', semesterId)
  if (courseId) body.append('course_id', courseId)
  const response = await apiClient.post<Material>('/materials', body, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return response.data
}

export async function fetchMaterial(materialId: string) {
  const response = await apiClient.get<Material>(`/materials/${materialId}`)
  return response.data
}

export async function fetchMaterialNote(materialId: string) {
  const response = await apiClient.get<GeneratedNote>(`/materials/${materialId}/note`)
  return response.data
}

export async function reprocessMaterial(materialId: string) {
  const response = await apiClient.post<Material>(`/materials/${materialId}/process`)
  return response.data
}

export async function deleteMaterial(materialId: string) {
  await apiClient.delete(`/materials/${materialId}`)
}

export async function moveMaterial(materialId: string, semesterId: string | null) {
  const { data } = await apiClient.patch<Material>(`/materials/${materialId}`, { semester_id: semesterId })
  return data
}
