import { apiClient } from './client'

export interface AcademicSettings {
  entry_year: number
  program_years: number
}

export interface AcademicPeriod {
  id: string
  academic_year: number
  half: 1 | 2
  name: string
  is_final: boolean
}

interface AcademicData {
  settings: AcademicSettings | null
  periods: AcademicPeriod[]
}

export async function fetchAcademicData() {
  const { data } = await apiClient.get<AcademicData>('/academic')
  return data
}

export async function saveAcademicSettings(settings: AcademicSettings) {
  const { data } = await apiClient.put<AcademicData>('/academic/settings', settings)
  return data
}

export async function createAcademicPeriod(input: Pick<AcademicPeriod, 'academic_year' | 'half' | 'name'>) {
  const { data } = await apiClient.post<AcademicPeriod>('/academic/periods', input)
  return data
}
