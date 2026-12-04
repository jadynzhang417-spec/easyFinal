<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiError } from '@/api/client'
import { fetchCourses } from '@/api/courses'
import { createTask, deleteTask, fetchTasks, updateTask } from '@/api/tasks'
import AppDialog from '@/components/AppDialog.vue'
import AppShell from '@/components/AppShell.vue'
import DateField from '@/components/DateField.vue'
import PageHeading from '@/components/PageHeading.vue'
import PeriodField from '@/components/PeriodField.vue'
import { useAcademicStore } from '@/stores/academic'
import { useAuthStore } from '@/stores/auth'
import { useGuestStore } from '@/stores/guest'
import type { Course, StudyTask } from '@/types'
import { dateKey, localToday } from '@/utils/dates'

const auth = useAuthStore()
const academic = useAcademicStore()
const guest = useGuestStore()
const accountTasks = ref<StudyTask[]>([])
const accountCourses = ref<Course[]>([])
const courses = computed(() => auth.user ? accountCourses.value : guest.courses)
const tasks = computed(() => auth.user ? accountTasks.value : guest.tasks)
const courseNames = computed(() => new Map(courses.value.map((course) => [course.id, course.name])))
const courseFilter = ref('')
const visibleTasks = computed(() => tasks.value
  .filter((task) => !courseFilter.value || task.courseId === courseFilter.value)
  .sort((first, second) => first.plannedDate.localeCompare(second.plannedDate)),
)

function newDraft() {
  return {
    title: '', courseId: '', plannedDate: academic.periodId ? '' : dateKey(localToday.value),
    estimatedMinutes: 30, notes: '', periodId: academic.periodId ?? '',
  }
}

const draft = reactive(newDraft())
const destinationSemester = computed(() => academic.semesters.find(
  (semester) => semester.periods.some((period) => period.id === draft.periodId),
)?.id ?? null)
const canSelectCourse = computed(() => !auth.user || academic.semesterId === destinationSemester.value)
const titleInput = ref<HTMLInputElement>()
const editingId = ref('')
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
const formError = ref('')
const feedback = ref('')
const deleteOpen = ref(false)
const deleteTarget = ref<StudyTask | null>(null)
const deleting = ref(false)
const deleteError = ref('')
const dateFormatter = new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' })

watch([() => auth.user?.id, () => academic.ready, () => academic.queryPeriod, () => academic.semesterId], async ([userId, ready, period, semester], _, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  accountTasks.value = []
  accountCourses.value = []
  courseFilter.value = ''
  loadError.value = ''
  feedback.value = ''
  resetForm()
  deleteOpen.value = false
  deleteTarget.value = null
  loading.value = Boolean(userId)
  if (!userId || !ready) return
  const [loadedTasks, loadedCourses] = await Promise.allSettled([fetchTasks(undefined, period), fetchCourses(semester)])
  if (!current) return
  if (loadedTasks.status === 'fulfilled') accountTasks.value = loadedTasks.value
  else loadError.value = getApiError(loadedTasks.reason)
  if (loadedCourses.status === 'fulfilled') accountCourses.value = loadedCourses.value
  else loadError.value ||= getApiError(loadedCourses.reason)
  loading.value = false
}, { immediate: true })

watch(localToday, (next, previous) => {
  if (!editingId.value && draft.plannedDate === dateKey(previous)) {
    draft.plannedDate = dateKey(next)
  }
})

function resetForm() {
  Object.assign(draft, newDraft())
  editingId.value = ''
  formError.value = ''
}

function changeTaskPeriod(next: string) {
  if (draft.periodId === next) return
  draft.periodId = next
  if (!canSelectCourse.value || !courses.value.some((course) => course.id === draft.courseId)) {
    draft.courseId = ''
  }
}

async function editTask(task: StudyTask) {
  editingId.value = task.id
  Object.assign(draft, {
    title: task.title,
    courseId: task.courseId ?? '',
    plannedDate: task.plannedDate,
    estimatedMinutes: task.estimatedMinutes,
    notes: task.notes ?? '',
    periodId: task.periodId ?? '',
  })
  formError.value = ''
  feedback.value = ''
  await nextTick()
  titleInput.value?.focus()
}

async function saveTask() {
  if (!auth.initialized || loading.value || saving.value) return
  const title = draft.title.trim()
  if (!title || !draft.plannedDate) {
    formError.value = '请填写复习内容和日期。'
    return
  }
  const userId = auth.user?.id
  const visiblePeriod = academic.periodId
  const id = editingId.value
  const input = {
    title,
    courseId: draft.courseId || undefined,
    plannedDate: draft.plannedDate,
    estimatedMinutes: draft.estimatedMinutes,
    notes: draft.notes.trim(),
    periodId: draft.periodId || null,
  }
  formError.value = ''
  feedback.value = ''
  saving.value = true
  try {
    const existing = tasks.value.find((task) => task.id === id)
    const saved: StudyTask = userId
      ? await (id ? updateTask(id, input) : createTask(input))
      : {
          id: id || crypto.randomUUID(),
          courseName: '未关联课程',
          status: 'pending',
          priority: 'medium',
          source: 'manual',
          ...existing,
          ...input,
        }
    if (auth.user?.id !== userId || academic.periodId !== visiblePeriod) return
    const index = tasks.value.findIndex((task) => task.id === saved.id)
    if (userId && saved.periodId !== visiblePeriod) {
      if (index !== -1) tasks.value.splice(index, 1)
      resetForm()
      feedback.value = '计划已移到所选考试分类。'
      return
    }
    if (index === -1) tasks.value.push(saved)
    else tasks.value[index] = saved
    if (courseFilter.value && saved.courseId !== courseFilter.value) courseFilter.value = ''
    resetForm()
    feedback.value = id ? '修改已保存。' : '已加入复习日历。'
  } catch (error) {
    if (auth.user?.id === userId && academic.periodId === visiblePeriod) formError.value = getApiError(error)
  } finally {
    saving.value = false
  }
}

function confirmDelete(task: StudyTask) {
  deleteTarget.value = task
  deleteError.value = ''
  deleteOpen.value = true
}

async function removeTask() {
  const task = deleteTarget.value
  if (!task || deleting.value) return
  const userId = auth.user?.id
  const visiblePeriod = academic.periodId
  deleting.value = true
  deleteError.value = ''
  try {
    if (userId) await deleteTask(task.id)
    if (auth.user?.id !== userId || academic.periodId !== visiblePeriod) return
    const index = tasks.value.findIndex((item) => item.id === task.id)
    if (index !== -1) tasks.value.splice(index, 1)
    if (editingId.value === task.id) resetForm()
    deleteOpen.value = false
    deleteTarget.value = null
    feedback.value = '已从计划和日历移除。'
  } catch (error) {
    if (auth.user?.id === userId && academic.periodId === visiblePeriod) deleteError.value = getApiError(error)
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <AppShell academic>
    <PageHeading title="复习计划" description="自己安排课程、日期和要复习的内容。" />

    <section class="panel manual-plan-editor">
      <div class="panel-heading">
        <h2>{{ editingId ? '编辑复习计划' : '添加复习计划' }}</h2>
      </div>
      <form class="manual-plan-form" @submit.prevent="saveTask">
        <label>复习内容<input ref="titleInput" v-model="draft.title" required maxlength="180" placeholder="例如：重做第三章的错题" /></label>
        <label>课程<select v-model="draft.courseId" :disabled="!canSelectCourse"><option value="">不关联课程</option><option v-if="draft.courseId && !courses.some((course) => course.id === draft.courseId)" :value="draft.courseId">原关联课程</option><option v-for="course in courses" :key="course.id" :value="course.id">{{ course.name }}</option></select></label>
        <DateField v-model="draft.plannedDate" label="复习日期" :initial-date="academic.calendarHint" required />
        <label>预计时长（分钟）<input v-model.number="draft.estimatedMinutes" type="number" min="1" max="1440" required /></label>
        <label class="manual-plan-notes">备注（选填）<textarea v-model="draft.notes" rows="2" maxlength="2000" placeholder="补充页码、题号或需要带的资料" /></label>
        <PeriodField v-if="editingId && academic.semesters.length" :model-value="draft.periodId" class="academic-assignment" @update:model-value="changeTaskPeriod" />
        <p v-if="!canSelectCourse" class="empty-copy">跨学期移动后，可以在目标学期重新关联课程。</p>
        <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
        <p v-if="feedback" class="form-message" role="status">{{ feedback }}</p>
        <div class="manual-plan-actions">
          <p v-if="auth.initialized && !auth.user" class="empty-copy">游客计划保留到本次预览结束。</p>
          <button v-if="editingId" class="button" type="button" :disabled="saving" @click="resetForm">取消编辑</button>
          <button class="button button-dark" type="submit" :disabled="!auth.initialized || loading || saving" :aria-busy="saving">{{ saving ? '正在保存' : editingId ? '保存修改' : '加入日程' }}</button>
        </div>
      </form>
    </section>

    <section class="panel plan-list-panel">
      <div class="panel-heading manual-plan-heading">
        <h2>已安排</h2>
        <label v-if="courses.length">按课程查看<select v-model="courseFilter"><option value="">全部课程</option><option v-for="course in courses" :key="course.id" :value="course.id">{{ course.name }}</option></select></label>
      </div>
      <p v-if="loadError" class="form-error" role="alert">{{ loadError }}</p>
      <p v-if="loading" class="empty-copy plan-empty" role="status">正在读取计划…</p>
      <p v-else-if="!visibleTasks.length" class="empty-copy plan-empty">{{ courseFilter ? '这门课还没有复习任务。' : '还没有安排，填写上方表单添加一项。' }}</p>
      <ul v-else class="manual-plan-list">
        <li v-for="task in visibleTasks" :key="task.id">
          <time :datetime="task.plannedDate">{{ dateFormatter.format(new Date(task.plannedDate)) }}</time>
          <div class="manual-plan-task">
            <strong>{{ task.title }}</strong>
            <span>{{ courseNames.get(task.courseId ?? '') ?? task.courseName }} · {{ task.estimatedMinutes }} 分钟<span v-if="task.status === 'completed'"> · 已完成</span></span>
            <p v-if="task.notes">{{ task.notes }}</p>
            <RouterLink class="text-link plan-calendar-link" :to="{ name: 'calendar', query: { date: task.plannedDate } }">在日历查看</RouterLink>
          </div>
          <div class="manual-plan-item-actions">
            <button type="button" class="button" :disabled="saving" :aria-label="'编辑 ' + task.title" @click="editTask(task)">编辑</button>
            <button type="button" class="button" :disabled="saving" :aria-label="'移除 ' + task.title" @click="confirmDelete(task)">移除</button>
          </div>
        </li>
      </ul>
    </section>

    <AppDialog v-model="deleteOpen" title="移除这项计划？" :busy="deleting">
      <p>「{{ deleteTarget?.title }}」也会从日历和对应日期的待办移除。</p>
      <p v-if="deleteError" class="form-error" role="alert">{{ deleteError }}</p>
      <div class="dialog-actions">
        <button class="button" type="button" :disabled="deleting" autofocus @click="deleteOpen = false">取消</button>
        <button class="button button-dark" type="button" :disabled="deleting" :aria-busy="deleting" @click="removeTask">{{ deleting ? '正在移除' : '确认移除' }}</button>
      </div>
    </AppDialog>
  </AppShell>
</template>
