<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiError } from '@/api/client'
import { fetchCourses } from '@/api/courses'
import { createTask, fetchTasks, updateTaskStatus } from '@/api/tasks'
import AppShell from '@/components/AppShell.vue'
import PageHeading from '@/components/PageHeading.vue'
import { useAcademicStore } from '@/stores/academic'
import { useAuthStore } from '@/stores/auth'
import { useGuestStore } from '@/stores/guest'
import type { Course, StudyTask } from '@/types'
import { addDays, compareCourseExams, dateKey, examScheduleLabel, localToday, shortDate, startOfWeek } from '@/utils/dates'

const auth = useAuthStore()
const academic = useAcademicStore()
const guest = useGuestStore()
const today = localToday
const todayKey = computed(() => dateKey(today.value))
const monday = computed(() => startOfWeek(today.value))
const sunday = computed(() => addDays(monday.value, 6))
const startKey = computed(() => dateKey(monday.value))
const endKey = computed(() => dateKey(sunday.value))
const accountTasks = ref<StudyTask[]>([])
const accountCourses = ref<Course[]>([])
const tasks = computed(() => auth.user ? accountTasks.value : guest.tasks)
const courses = computed(() => auth.user ? accountCourses.value : guest.courses)
const selectedCourse = ref('')
const showForm = ref(false)
const loading = ref(false)
const saving = ref(false)
const updating = ref(new Set<string>())
const errorMessage = ref('')
const feedback = ref('')
const draft = reactive({ title: '', courseId: '', estimatedMinutes: 30 })

const todaysTasks = computed(() => tasks.value.filter((task) => task.plannedDate === todayKey.value))
const visibleTasks = computed(() => todaysTasks.value.filter(
  (task) => !selectedCourse.value || task.courseId === selectedCourse.value,
))
const courseNames = computed(() => new Map(courses.value.map((course) => [course.id, course.name])))
const completedCount = computed(() => visibleTasks.value.filter((task) => task.status === 'completed').length)
const completionPercent = computed(() => Math.round(completedCount.value / Math.max(visibleTasks.value.length, 1) * 100))
const plannedMinutes = computed(() => visibleTasks.value.reduce((total, task) => total + task.estimatedMinutes, 0))
const nextExam = computed(() => courses.value
  .filter((course) => course.examDate && course.examDate >= todayKey.value)
  .sort(compareCourseExams)[0],
)
const week = computed(() => Array.from({ length: 7 }, (_, index) => {
  const date = addDays(monday.value, index)
  const key = dateKey(date)
  const dailyTasks = tasks.value.filter((task) => task.plannedDate === key)
  return {
    key,
    label: date.toLocaleDateString('zh-CN', { weekday: 'short' }),
    minutes: dailyTasks.reduce((total, task) => total + task.estimatedMinutes, 0),
    completion: Math.round(dailyTasks.filter((task) => task.status === 'completed').length / Math.max(1, dailyTasks.length) * 100),
  }
}))

watch([() => auth.user?.id, () => academic.ready, () => academic.queryPeriod, () => academic.semesterId, startKey, endKey], async ([userId, ready, period, semester, start, end], _, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  selectedCourse.value = ''
  showForm.value = false
  accountTasks.value = []
  accountCourses.value = []
  errorMessage.value = ''
  feedback.value = ''
  loading.value = Boolean(userId)
  if (!userId || !ready) return
  try {
    const [loadedTasks, loadedCourses] = await Promise.all([
      fetchTasks({ start_date: start, end_date: end }, period),
      fetchCourses(semester),
    ])
    if (!current) return
    accountTasks.value = loadedTasks
    accountCourses.value = loadedCourses
  } catch (error) {
    if (current) errorMessage.value = getApiError(error)
  } finally {
    if (current) loading.value = false
  }
}, { immediate: true })

async function toggleTask(task: StudyTask) {
  if (updating.value.has(task.id)) return
  const userId = auth.user?.id
  const visiblePeriod = academic.periodId
  const status = task.status === 'completed' ? 'pending' : 'completed'
  if (!userId) {
    task.status = status
    return
  }
  updating.value.add(task.id)
  errorMessage.value = ''
  try {
    await updateTaskStatus(task.id, status)
    if (auth.user?.id === userId && academic.periodId === visiblePeriod) task.status = status
  } catch (error) {
    if (auth.user?.id === userId && academic.periodId === visiblePeriod) errorMessage.value = getApiError(error)
  } finally {
    updating.value.delete(task.id)
  }
}

async function addTask() {
  const title = draft.title.trim()
  const userId = auth.user?.id
  const visiblePeriod = academic.periodId
  if (!title || !auth.initialized || loading.value || saving.value) return
  saving.value = true
  errorMessage.value = ''
  feedback.value = ''
  try {
    const input = {
      title,
      courseId: draft.courseId || undefined,
      estimatedMinutes: draft.estimatedMinutes,
      plannedDate: todayKey.value,
      periodId: visiblePeriod,
    }
    const task: StudyTask = userId ? await createTask(input) : {
      ...input,
      id: crypto.randomUUID(),
      courseName: '未关联课程',
      status: 'pending',
      priority: 'medium',
      source: 'manual',
    }
    if (auth.user?.id !== userId || academic.periodId !== visiblePeriod) return
    tasks.value.push(task)
    selectedCourse.value = task.courseId ?? ''
    Object.assign(draft, { title: '', courseId: '', estimatedMinutes: 30 })
    showForm.value = false
    feedback.value = '任务已添加。'
  } catch (error) {
    if (auth.user?.id === userId && academic.periodId === visiblePeriod) errorMessage.value = getApiError(error)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AppShell academic>
    <PageHeading title="今日任务" :description="shortDate(today)">
      <template #actions>
        <button class="button button-primary" type="button" :disabled="!auth.initialized || loading" :aria-expanded="showForm" @click="draft.courseId = selectedCourse; showForm = !showForm">{{ showForm ? '收起表单' : '添加任务' }}</button>
      </template>
    </PageHeading>

    <form v-if="showForm" class="panel compact-form task-form" @submit.prevent="addTask">
      <label>任务名称<input v-model="draft.title" required maxlength="180" placeholder="例如：整理第二章的错题" /></label>
      <label>关联课程<select v-model="draft.courseId"><option value="">不关联课程</option><option v-for="course in courses" :key="course.id" :value="course.id">{{ course.name }}</option></select></label>
      <label>预计时长（分钟）<input v-model.number="draft.estimatedMinutes" type="number" min="1" max="1440" required /></label>
      <button class="button button-dark" type="submit" :disabled="saving || !draft.title.trim()">{{ saving ? '正在保存' : '保存任务' }}</button>
      <p v-if="!courses.length" class="empty-copy task-form-note">还没有可关联的课程。<RouterLink class="text-link" to="/courses">去添加课程</RouterLink></p>
      <p v-if="!auth.user" class="empty-copy task-form-note">游客任务会保留到本次预览结束。<RouterLink class="text-link" to="/login">登录使用个人待办</RouterLink></p>
    </form>
    <p v-if="errorMessage" class="form-error task-feedback" role="alert">{{ errorMessage }}</p>
    <p v-if="feedback" class="form-message task-feedback" role="status">{{ feedback }}</p>

    <section class="dashboard-grid">
      <article class="panel task-panel">
        <div class="panel-heading">
          <div>
            <p class="eyebrow">今日进度</p>
            <h2>已完成 {{ completedCount }} / {{ visibleTasks.length }}</h2>
          </div>
          <label v-if="courses.length">按课程查看<select v-model="selectedCourse"><option value="">全部课程</option><option v-for="course in courses" :key="course.id" :value="course.id">{{ course.name }}</option></select></label>
        </div>

        <div class="progress-track" aria-label="今日任务完成进度">
          <span :style="{ width: completionPercent + '%' }"></span>
        </div>

        <p v-if="loading" class="empty-copy" role="status">正在加载任务…</p>
        <p v-else-if="!visibleTasks.length" class="empty-copy">今天没有{{ selectedCourse ? '这门课的' : '' }}待办任务。</p>
        <ul v-else class="task-list">
          <li v-for="task in visibleTasks" :key="task.id" :class="{ completed: task.status === 'completed' }">
            <button
              class="task-checkbox"
              type="button"
              :disabled="updating.has(task.id)"
              :aria-label="(task.status === 'completed' ? '标记为未完成：' : '标记为已完成：') + task.title"
              :aria-pressed="task.status === 'completed'"
              @click="toggleTask(task)"
            >
              <span></span>
            </button>
            <strong>{{ courseNames.get(task.courseId ?? '') ?? task.courseName }}</strong>
            <span class="task-title">{{ task.title }}</span>
            <time>{{ task.estimatedMinutes }}分钟</time>
          </li>
        </ul>
      </article>

      <aside class="summary-stack">
        <article class="panel summary-card">
          <p class="eyebrow">今日预计</p>
          <strong>{{ Math.floor(plannedMinutes / 60) }}小时{{ plannedMinutes % 60 }}分钟</strong>
        </article>
        <article v-if="nextExam" class="panel summary-card">
          <p class="eyebrow">最近考试</p>
          <strong>{{ nextExam.name }}</strong>
          <p>{{ examScheduleLabel(nextExam.examDate, nextExam.examStartTime, nextExam.examEndTime) }} · {{ nextExam.examType }}</p>
        </article>
      </aside>
    </section>

    <section class="panel weekly-panel">
      <div class="panel-heading">
        <div>
          <p class="eyebrow">{{ shortDate(monday) }}—{{ shortDate(sunday) }}</p>
          <h2>本周安排</h2>
        </div>
      </div>
      <div class="week-strip">
        <article v-for="day in week" :key="day.key" :class="{ active: day.key === todayKey }">
          <strong>{{ day.label }}</strong>
          <span>{{ day.minutes }}分钟</span>
          <div class="mini-progress"><span :style="{ width: day.completion + '%' }"></span></div>
        </article>
      </div>
    </section>
  </AppShell>
</template>

