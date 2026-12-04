import { readonly, shallowRef } from 'vue'

import type { Course } from '@/types'

export function dateKey(date: Date) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

export function addDays(date: Date, days: number) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days)
}

export function fromDateKey(value: string) {
  const [year, month, day] = value.split('-').map(Number)
  return new Date(year!, month! - 1, day!)
}

export function startOfWeek(date: Date) {
  return addDays(date, -((date.getDay() + 6) % 7))
}

export function shortDate(date: Date) {
  return date.toLocaleDateString('zh-CN', { month: 'long', day: 'numeric' })
}

export function examTimeRange(start: string, end: string) {
  return start && end ? `${start}–${end}` : ''
}

export function examScheduleLabel(date: string, start: string, end: string) {
  if (!date) return '待定'
  const range = examTimeRange(start, end)
  return range ? `${date} ${range}` : date
}

export function compareCourseExams(a: Course, b: Course) {
  return Number(!a.examDate) - Number(!b.examDate)
    || a.examDate.localeCompare(b.examDate)
    || Number(!a.examStartTime) - Number(!b.examStartTime)
    || a.examStartTime.localeCompare(b.examStartTime)
}

const currentDay = shallowRef(addDays(new Date(), 0))
export const localToday = readonly(currentDay)

export function startLocalDayClock() {
  let timer: number
  function refresh() {
    window.clearTimeout(timer)
    const now = new Date()
    if (dateKey(now) !== dateKey(currentDay.value)) currentDay.value = addDays(now, 0)
    const nextMidnight = addDays(now, 1).getTime()
    timer = window.setTimeout(refresh, Math.min(60_000, nextMidnight - now.getTime()))
  }
  refresh()
  window.addEventListener('focus', refresh)
  document.addEventListener('visibilitychange', refresh)
  return () => {
    window.clearTimeout(timer)
    window.removeEventListener('focus', refresh)
    document.removeEventListener('visibilitychange', refresh)
  }
}
