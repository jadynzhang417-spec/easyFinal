<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { getApiError } from '@/api/client'
import { fetchCourses } from '@/api/courses'
import { fetchStudyLog, saveStudyLog, type StudyLogInput } from '@/api/studyLogs'
import { fetchTasks } from '@/api/tasks'
import AppShell from '@/components/AppShell.vue'
import CalendarExamList from '@/components/CalendarExamList.vue'
import PageHeading from '@/components/PageHeading.vue'
import { useAcademicStore } from '@/stores/academic'
import { useAuthStore } from '@/stores/auth'
import { useGuestStore } from '@/stores/guest'
import type { Course, StudyTask } from '@/types'
import { addDays, compareCourseExams, dateKey, examTimeRange, fromDateKey, localToday, shortDate, startOfWeek } from '@/utils/dates'

const auth = useAuthStore()
const academic = useAcademicStore()
const guest = useGuestStore()
const route = useRoute()
const views = ['月', '周', '日'] as const
const weekdays = ['一', '二', '三', '四', '五', '六', '日']
const today = localToday
const view = ref<(typeof views)[number]>('月')

function requestedDate() {
  const query = route.query.date
  if (typeof query !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(query)) return
  const date = fromDateKey(query)
  if (dateKey(date) === query) return date
}

const selected = ref(requestedDate() ?? today.value)
const selectedKey = computed(() => dateKey(selected.value))
const accountTasks = ref<StudyTask[]>([])
const accountCourses = ref<Course[]>([])
const courses = computed(() => auth.user ? accountCourses.value : guest.courses)
const courseNames = computed(() => new Map(courses.value.map((course) => [course.id, course.name])))
const log = ref<StudyLogInput>({ actual_minutes: 0, content: '', reflection: '' })
const taskError = ref('')
const examError = ref('')
const logError = ref('')
const logMessage = ref('')
const loadingTasks = ref(false)
const loadingLog = ref(false)
const saving = ref(false)

const dates = computed(() => {
  const date = selected.value
  if (view.value === '日') return [date]
  if (view.value === '周') {
    const monday = startOfWeek(date)
    return Array.from({ length: 7 }, (_, index) => addDays(monday, index))
  }
  const monthStart = new Date(date.getFullYear(), date.getMonth(), 1)
  const monthEnd = new Date(date.getFullYear(), date.getMonth() + 1, 0)
  const first = startOfWeek(monthStart)
  const last = addDays(startOfWeek(monthEnd), 6)
  const days: Date[] = []
  for (let cell = first; cell <= last; cell = addDays(cell, 1)) days.push(cell)
  return days
})
const firstKey = computed(() => dateKey(dates.value[0]!))
const lastDate = computed(() => dates.value[dates.value.length - 1]!)
const lastKey = computed(() => dateKey(lastDate.value))
const heading = computed(() => {
  if (view.value === '月') {
    return selected.value.toLocaleDateString('zh-CN', { year: 'numeric', month: 'long' })
  }
  if (view.value === '日') return selected.value.toLocaleDateString('zh-CN', { dateStyle: 'full' })
  return shortDate(dates.value[0]!) + ' – ' + shortDate(lastDate.value)
})
const tasksByDate = computed(() => {
  const days = new Map<string, StudyTask[]>()
  for (const task of auth.user ? accountTasks.value : guest.tasks) {
    const day = days.get(task.plannedDate) ?? []
    day.push(task)
    days.set(task.plannedDate, day)
  }
  return days
})
const examsByDate = computed(() => {
  const days = new Map<string, Course[]>()
  for (const course of [...courses.value].sort(compareCourseExams)) {
    if (!course.examDate) continue
    const exams = days.get(course.examDate) ?? []
    exams.push(course)
    days.set(course.examDate, exams)
  }
  return days
})
const cells = computed(() => dates.value.map((date) => {
  const key = dateKey(date)
  const exams = examsByDate.value.get(key) ?? []
  const tasks = tasksByDate.value.get(key) ?? []
  return { date, key, exams, tasks }
}))
const selectedExams = computed(() => examsByDate.value.get(selectedKey.value) ?? [])
const selectedTasks = computed(() => tasksByDate.value.get(selectedKey.value) ?? [])
const plannedMinutes = computed(() => selectedTasks.value.reduce((total, task) => total + task.estimatedMinutes, 0))

function movePeriod(direction: number) {
  const date = selected.value
  selected.value = view.value === '月'
    ? new Date(date.getFullYear(), date.getMonth() + direction, 1)
    : addDays(date, direction * (view.value === '周' ? 7 : 1))
}

watch(today, (next, previous) => {
  if (dateKey(selected.value) === dateKey(previous)) selected.value = next
})

watch(() => route.query.date, () => {
  const date = requestedDate()
  if (date) selected.value = date
})

let firstScope = true
watch([() => auth.user?.id, () => academic.ready, () => academic.periodId], async ([userId, ready, period], _, onCleanup) => {
  if (!userId || !ready) return
  const explicitDate = firstScope ? requestedDate() : undefined
  firstScope = false
  if (explicitDate) {
    selected.value = explicitDate
    return
  }
  const hint = academic.calendarHint
  selected.value = fromDateKey(hint)
  if (!period || hint === dateKey(today.value)) return

  let current = true
  onCleanup(() => { current = false })
  try {
    const tasks = await fetchTasks(undefined, period)
    const last = tasks[tasks.length - 1]
    if (current && last && selectedKey.value === hint) {
      selected.value = fromDateKey(last.plannedDate)
    }
  } catch {
    // The date range request separately reports errors for the visible calendar.
  }
}, { immediate: true })

watch([() => auth.user?.id, () => academic.ready, () => academic.queryPeriod, firstKey, lastKey], async ([userId, ready, period, start, end], _, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  taskError.value = ''
  accountTasks.value = []
  loadingTasks.value = Boolean(userId)
  if (!userId || !ready) return
  try {
    const result = await fetchTasks({ start_date: start, end_date: end }, period)
    if (current) accountTasks.value = result
  } catch (error) {
    if (current) taskError.value = getApiError(error)
  } finally {
    if (current) loadingTasks.value = false
  }
}, { immediate: true })

watch([() => auth.user?.id, () => academic.ready, () => academic.semesterId], async ([userId, ready, semester], _, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  accountCourses.value = []
  examError.value = ''
  if (!userId || !ready) return
  try {
    const result = await fetchCourses(semester)
    if (current) accountCourses.value = result
  } catch (error) {
    if (current) examError.value = getApiError(error)
  }
}, { immediate: true })

watch([() => auth.user?.id, () => academic.ready, () => academic.queryPeriod, selectedKey], async ([userId, ready, period, day], _, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  log.value = { actual_minutes: 0, content: '', reflection: '' }
  logError.value = ''
  logMessage.value = ''
  loadingLog.value = Boolean(userId)
  if (!userId || !ready) return
  try {
    const data = await fetchStudyLog(day, period)
    if (current && data) log.value = data
  } catch (error) {
    if (current) logError.value = getApiError(error)
  } finally {
    if (current) loadingLog.value = false
  }
}, { immediate: true })

async function persistLog() {
  if (!auth.user || loadingLog.value || saving.value) return
  const day = selectedKey.value
  const userId = auth.user.id
  const period = academic.queryPeriod
  const isCurrent = () => selectedKey.value === day && auth.user?.id === userId && academic.queryPeriod === period
  const { actual_minutes, content, reflection } = log.value
  saving.value = true
  logMessage.value = ''
  logError.value = ''
  try {
    await saveStudyLog(day, { actual_minutes, content, reflection }, period)
    if (isCurrent()) logMessage.value = '复习记录已保存。'
  } catch (error) {
    if (isCurrent()) logError.value = getApiError(error)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AppShell academic>
    <PageHeading title="复习日历" description="查看考试和复习安排，记录实际复习内容。">
      <template #actions>
        <div class="segmented-control" aria-label="日历视图">
          <button v-for="item in views" :key="item" type="button" :aria-pressed="view === item" :class="{ active: view === item }" @click="view = item">{{ item }}</button>
        </div>
      </template>
    </PageHeading>

    <section class="calendar-layout">
      <article class="panel calendar-panel">
        <div class="calendar-title calendar-toolbar">
          <strong>{{ heading }}</strong>
          <div>
            <button class="button" type="button" :aria-label="'上一' + view" @click="movePeriod(-1)">上一{{ view }}</button>
            <button class="button" type="button" @click="selected = today">今天</button>
            <button class="button" type="button" :aria-label="'下一' + view" @click="movePeriod(1)">下一{{ view }}</button>
          </div>
        </div>
        <p v-if="taskError" class="form-error" role="alert">{{ taskError }}</p>
        <p v-if="examError" class="form-error" role="alert">考试安排加载失败。{{ examError }}</p>
        <p v-if="loadingTasks" class="empty-copy" role="status">正在加载任务…</p>
        <template v-if="view !== '日'">
          <div class="calendar-weekdays"><span v-for="day in weekdays" :key="day">周{{ day }}</span></div>
          <div class="calendar-grid">
            <button
              v-for="cell in cells"
              :key="cell.key"
              type="button"
              :aria-label="shortDate(cell.date) + (cell.exams.length ? '，' + cell.exams.length + ' 场考试' : '')"
              :aria-pressed="cell.key === selectedKey"
              :class="{ today: cell.key === dateKey(today), selected: cell.key === selectedKey, outside: view === '月' && cell.date.getMonth() !== selected.getMonth() }"
              @click="selected = cell.date"
            >
              <span>{{ cell.date.getDate() }}</span>
              <small
                v-for="exam in cell.exams.slice(0, 2)"
                :key="exam.id"
                class="calendar-exam-chip"
                :title="exam.name + ' · ' + (examTimeRange(exam.examStartTime, exam.examEndTime) || '时间待定')"
              >考试 · {{ exam.name }}</small>
              <small v-if="cell.exams.length" class="calendar-exam-compact" aria-hidden="true">考试</small>
              <small v-for="task in cell.tasks.slice(0, Math.max(0, 2 - cell.exams.length))" :key="task.id" :class="{ 'calendar-completed': task.status === 'completed' }">{{ task.title }}</small>
              <span v-if="cell.exams.length + cell.tasks.length > 2" class="calendar-more">共 {{ cell.exams.length + cell.tasks.length }} 项</span>
            </button>
          </div>
        </template>
        <div v-else class="calendar-day">
          <CalendarExamList :exams="selectedExams" />
          <h2>当日安排</h2>
          <p class="empty-copy">{{ selectedTasks.length }} 项任务 · 计划 {{ plannedMinutes }} 分钟</p>
          <ul v-if="selectedTasks.length" class="calendar-day-list">
            <li v-for="task in selectedTasks" :key="task.id">
              <strong>{{ task.title }}</strong>
              <span>{{ courseNames.get(task.courseId ?? '') ?? task.courseName }} · {{ task.estimatedMinutes }} 分钟 · {{ task.status === 'completed' ? '已完成' : '未完成' }}</span>
            </li>
          </ul>
          <p v-else-if="!loadingTasks" class="empty-copy">这一天还没有安排任务。</p>
        </div>
      </article>

      <aside class="panel day-detail">
        <div v-if="view !== '日'">
          <p class="eyebrow">{{ shortDate(selected) }} · 计划 {{ plannedMinutes }} 分钟</p>
          <CalendarExamList :exams="selectedExams" />
          <h2>当日安排</h2>
          <ul v-if="selectedTasks.length" class="day-tasks">
            <li v-for="task in selectedTasks" :key="task.id">
              <strong>{{ task.title }}</strong>
              <span>{{ courseNames.get(task.courseId ?? '') ?? task.courseName }} · {{ task.estimatedMinutes }} 分钟 · {{ task.status === 'completed' ? '已完成' : '未完成' }}</span>
            </li>
          </ul>
          <p v-else-if="!loadingTasks" class="empty-copy">这一天还没有安排任务。</p>
        </div>
        <h2 class="study-log-title">复习记录</h2>
        <p v-if="loadingLog" class="empty-copy" role="status">正在读取记录…</p>
        <form v-else-if="auth.user" class="study-log-form" @submit.prevent="persistLog" @input="logMessage = ''">
          <label>实际复习时长（分钟）<input v-model.number="log.actual_minutes" type="number" min="0" max="1440" required :disabled="saving" /></label>
          <label>复习内容<textarea v-model="log.content" rows="3" maxlength="4000" placeholder="例如：复习了第二章，完成第 3–6 题" :disabled="saving"></textarea></label>
          <label>碎碎念<textarea v-model="log.reflection" rows="4" maxlength="4000" placeholder="记录今天的状态、问题和想法" :disabled="saving"></textarea></label>
          <button class="button button-dark" type="submit" :disabled="saving">{{ saving ? '正在保存' : '保存记录' }}</button>
        </form>
        <RouterLink v-else class="button button-primary" to="/login">登录后记录</RouterLink>
        <p v-if="logError" class="form-error" role="alert">{{ logError }}</p>
        <p v-if="logMessage" class="form-message" role="status">{{ logMessage }}</p>
      </aside>
    </section>
  </AppShell>
</template>

