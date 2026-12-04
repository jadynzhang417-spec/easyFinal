import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

import { createAcademicPeriod, fetchAcademicData, saveAcademicSettings, type AcademicPeriod, type AcademicSettings } from '@/api/academic'
import { getApiError } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { dateKey, localToday } from '@/utils/dates'

const UNFILED = 'unfiled'
const yearNames = ['大一', '大二', '大三', '大四', '大五', '大六', '大七', '大八']

function termKey(period: AcademicPeriod) {
  return period.academic_year + '-' + period.half
}

function selectionStorage(userId: string) {
  return 'easyfinal-academic-selection-' + userId
}

function currentSemester() {
  const today = localToday.value
  const month = today.getMonth() + 1
  return {
    year: today.getFullYear() - (month >= 9 ? 0 : 1),
    half: month >= 9 || month === 1 ? 1 : 2,
  }
}

export const useAcademicStore = defineStore('academic', () => {
  const auth = useAuthStore()
  const settings = ref<AcademicSettings | null>(null)
  const periods = ref<AcademicPeriod[]>([])
  const selection = ref(UNFILED)
  const ready = ref(false)
  const error = ref('')
  let request = 0

  const semesters = computed(() => periods.value.filter((period) => period.is_final).map((period) => {
    const index = settings.value ? period.academic_year - settings.value.entry_year : -1
    const year = period.academic_year + '–' + (period.academic_year + 1)
    const yearName = index >= 0 && index < (settings.value?.program_years ?? 0) ? yearNames[index] : undefined
    const halfName = period.half === 1 ? '上' : '下'
    const label = yearName ? yearName + halfName + ' · ' + year : year + ' 学年 · ' + halfName + '学期'
    return {
      id: period.id,
      key: termKey(period),
      label,
      shortLabel: yearName ? yearName + halfName : period.academic_year + ' 学年' + halfName,
      academicYear: period.academic_year,
      half: period.half,
      periods: periods.value.filter((item) => termKey(item) === termKey(period)),
    }
  }))
  const activePeriod = computed(() => periods.value.find((period) => period.id === selection.value))
  const activeSemester = computed(() => {
    const period = activePeriod.value
    return period ? semesters.value.find((semester) => semester.key === termKey(period)) : undefined
  })
  const periodId = computed(() => activePeriod.value?.id ?? null)
  const semesterId = computed(() => activeSemester.value?.id ?? null)
  const queryPeriod = computed(() => periodId.value ?? UNFILED)

  function defaultSelection() {
    const { year, half } = currentSemester()
    const range = settings.value
    if (!range) return UNFILED
    const inProgram = periods.value.filter((period) => period.is_final &&
      period.academic_year >= range.entry_year &&
      period.academic_year < range.entry_year + range.program_years,
    )
    const matching = inProgram.find((period) => period.academic_year === year && period.half === half)
    return matching?.id ?? (year < range.entry_year ? inProgram[0]?.id : inProgram[inProgram.length - 1]?.id) ?? UNFILED
  }

  function selectPeriod(id: string) {
    if (id !== UNFILED && !periods.value.some((period) => period.id === id)) return
    selection.value = id
    if (auth.user) {
      try { localStorage.setItem(selectionStorage(auth.user.id), id) } catch { /* Session selection still works. */ }
    }
  }

  function selectSemester(key: string) {
    if (!key) {
      selectPeriod(UNFILED)
      return
    }
    const final = semesters.value.find((semester) => semester.key === key)?.periods.find((period) => period.is_final)
    if (final) selectPeriod(final.id)
  }

  async function reload(userId = auth.user?.id) {
    const id = ++request
    settings.value = null
    periods.value = []
    selection.value = UNFILED
    ready.value = !userId
    error.value = ''
    if (!userId) return
    try {
      const data = await fetchAcademicData()
      if (id !== request) return
      settings.value = data.settings
      periods.value = data.periods
      let stored: string | null = null
      try { stored = localStorage.getItem(selectionStorage(userId)) } catch { /* Use the suggested semester. */ }
      const valid = stored === UNFILED || data.periods.some((period) => period.id === stored)
      selection.value = stored && valid ? stored : defaultSelection()
    } catch (cause) {
      if (id === request) error.value = getApiError(cause)
    } finally {
      if (id === request) ready.value = true
    }
  }

  async function saveSettings(input: AcademicSettings) {
    const userId = auth.user?.id
    const data = await saveAcademicSettings(input)
    if (auth.user?.id !== userId) return
    const firstSave = !settings.value
    settings.value = data.settings
    periods.value = data.periods
    if (firstSave) selectPeriod(defaultSelection())
  }

  async function addPeriod(name: string) {
    const semester = activeSemester.value
    if (!auth.user || !semester) return
    const userId = auth.user.id
    const next = await createAcademicPeriod({ academic_year: semester.academicYear, half: semester.half, name })
    if (auth.user?.id !== userId) return
    periods.value.push(next)
    if (activeSemester.value?.key === semester.key) selectPeriod(next.id)
  }

  const calendarHint = computed(() => {
    const period = activePeriod.value
    const current = currentSemester()
    if (!period || (period.academic_year === current.year && period.half === current.half)) {
      return dateKey(localToday.value)
    }
    const year = period.academic_year + (period.half === 2 ? 1 : 0)
    const month = period.half === 1 ? (period.is_final ? 11 : 9) : (period.is_final ? 5 : 3)
    return dateKey(new Date(year, month, 1))
  })

  watch(() => auth.user?.id, (id) => { void reload(id) }, { immediate: true, flush: 'sync' })

  return {
    settings, semesters, activeSemester, activePeriod, selection, periodId, semesterId, queryPeriod, ready, error,
    calendarHint, selectPeriod, selectSemester, saveSettings, addPeriod, reload,
  }
})
