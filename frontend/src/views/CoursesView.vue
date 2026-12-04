<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiError } from '@/api/client'
import { createCourse as createCourseApi, deleteCourse, fetchCourses, updateCourse } from '@/api/courses'
import AppDialog from '@/components/AppDialog.vue'
import AppShell from '@/components/AppShell.vue'
import DateField from '@/components/DateField.vue'
import PageHeading from '@/components/PageHeading.vue'
import SemesterField from '@/components/SemesterField.vue'
import { useAcademicStore } from '@/stores/academic'
import { useAuthStore } from '@/stores/auth'
import { useGuestStore } from '@/stores/guest'
import type { Course } from '@/types'
import { compareCourseExams, dateKey, examScheduleLabel, localToday } from '@/utils/dates'

const showForm = ref(false)
const auth = useAuthStore()
const academic = useAcademicStore()
const guest = useGuestStore()
const accountCourses = ref<Course[]>([])
const courses = computed(() => auth.user ? accountCourses.value : guest.courses)
const sortedCourses = computed(() => [...courses.value].sort(compareCourseExams))
const editingId = ref('')
const destinationSemester = ref('')
const loading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const feedback = ref('')
const deleteOpen = ref(false)
const deleteTarget = ref<Course | null>(null)
const deleting = ref(false)
const deleteError = ref('')
const defaults: Omit<Course, 'id' | 'progress'> = {
  name: '',
  credit: 3,
  examDate: '',
  examStartTime: '',
  examEndTime: '',
  examType: '闭卷',
  targetScore: 85,
  difficulty: '一般',
  masteryLevel: 3,
  examScope: '',
}
const draft = reactive({ ...defaults })

const averageProgress = computed(() =>
  Math.round(courses.value.reduce((sum, course) => sum + course.progress, 0) / Math.max(1, courses.value.length)),
)
const nextExam = computed(() =>
  sortedCourses.value.find((course) => course.examDate >= dateKey(localToday.value)),
)

watch(
  [() => auth.user?.id, () => academic.ready, () => academic.semesterId],
  async ([user, ready, semester], _, onCleanup) => {
    let current = true
    onCleanup(() => { current = false })
    accountCourses.value = []
    showForm.value = false
    editingId.value = ''
    errorMessage.value = ''
    feedback.value = ''
    deleteOpen.value = false
    deleteTarget.value = null
    loading.value = Boolean(user)
    if (!user || !ready) return
    try {
      const result = await fetchCourses(semester)
      if (current) accountCourses.value = result
    } catch (error) {
      if (current) errorMessage.value = getApiError(error)
    } finally {
      if (current) loading.value = false
    }
  },
  { immediate: true },
)

function openForm(course?: Course) {
  Object.assign(draft, defaults)
  if (course) {
    const { id, progress, ...fields } = course
    Object.assign(draft, fields)
  }
  editingId.value = course?.id ?? ''
  destinationSemester.value = course?.semesterId ?? academic.semesterId ?? ''
  showForm.value = true
}

async function saveCourse() {
  if (!draft.name.trim() || saving.value || loading.value || !auth.initialized) return
  if (draft.examStartTime || draft.examEndTime) {
    if (!draft.examDate) {
      errorMessage.value = '请先选择考试日期。'
      return
    }
    if (!draft.examStartTime || !draft.examEndTime) {
      errorMessage.value = '请同时填写考试开始和结束时间。'
      return
    }
    if (draft.examStartTime >= draft.examEndTime) {
      errorMessage.value = '结束时间必须晚于开始时间。'
      return
    }
  }
  const userId = auth.user?.id
  const semester = academic.semesterId
  const id = editingId.value
  const input = { ...draft, name: draft.name.trim(), semesterId: destinationSemester.value || null }
  errorMessage.value = ''
  feedback.value = ''
  saving.value = true
  try {
    const course: Course = userId
      ? await (id ? updateCourse(id, input) : createCourseApi(input))
      : { ...input, id: id || crypto.randomUUID(), progress: courses.value.find((item) => item.id === id)?.progress ?? 0 }
    if (auth.user?.id !== userId || academic.semesterId !== semester) return
    const index = courses.value.findIndex((item) => item.id === course.id)
    if (userId && course.semesterId !== semester) {
      if (index !== -1) courses.value.splice(index, 1)
      feedback.value = '课程已移到所选学期。'
    } else if (index === -1) courses.value.push(course)
    else courses.value[index] = course
    showForm.value = false
  } catch (error) {
    if (auth.user?.id === userId && academic.semesterId === semester) errorMessage.value = getApiError(error)
  } finally {
    saving.value = false
  }
}

function updateExamDate(date: string) {
  draft.examDate = date
  if (!date) {
    draft.examStartTime = ''
    draft.examEndTime = ''
  }
}

function promptDelete(course: Course) {
  deleteTarget.value = course
  deleteError.value = ''
  deleteOpen.value = true
}

async function removeCourse() {
  const course = deleteTarget.value
  if (!course || deleting.value) return
  const userId = auth.user?.id
  const semester = academic.semesterId
  const current = () => auth.user?.id === userId && academic.semesterId === semester
  deleting.value = true
  deleteError.value = ''
  feedback.value = ''
  try {
    if (userId) await deleteCourse(course.id)
    if (!current()) return
    if (!userId) {
      for (const task of guest.tasks) {
        if (task.courseId !== course.id) continue
        task.courseId = undefined
        task.courseName = '未关联课程'
      }
    }
    const index = courses.value.findIndex((item) => item.id === course.id)
    if (index !== -1) courses.value.splice(index, 1)
    if (editingId.value === course.id) {
      showForm.value = false
      editingId.value = ''
    }
    deleteOpen.value = false
    deleteTarget.value = null
  } catch (error) {
    if (current()) deleteError.value = getApiError(error)
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <AppShell academic="semester">
    <PageHeading title="课程管理" description="管理本学期课程与考试安排。">
      <template #actions>
        <button class="button button-primary" type="button" :disabled="saving || loading || !auth.initialized" @click="openForm()">
          添加课程
        </button>
      </template>
    </PageHeading>

    <form v-if="showForm" class="panel compact-form course-form" @submit.prevent="saveCourse">
      <label>课程名称<input v-model="draft.name" required maxlength="120" placeholder="例如：计算机网络" /></label>
      <label>学分<input v-model.number="draft.credit" type="number" min="0" max="30" step="0.5" required /></label>
      <label>考查方式<select v-model="draft.examType"><option>闭卷</option><option>开卷</option><option>论文</option><option>答辩</option></select></label>
      <label>目标成绩<input v-model.number="draft.targetScore" type="number" min="0" max="100" required /></label>
      <div class="course-exam-schedule">
        <DateField :model-value="draft.examDate" label="考试日期" :initial-date="academic.calendarHint" @update:model-value="updateExamDate" />
        <label>开始时间（选填）<input v-model="draft.examStartTime" type="time" step="60" /></label>
        <label>结束时间（选填）<input v-model="draft.examEndTime" type="time" step="60" /></label>
      </div>
      <label>难度<select v-model="draft.difficulty"><option>简单</option><option>一般</option><option>困难</option></select></label>
      <label>掌握程度<select v-model.number="draft.masteryLevel"><option v-for="level in 5" :key="level" :value="level">{{ level }} / 5</option></select></label>
      <label class="course-scope">考试范围<textarea v-model="draft.examScope" rows="2" placeholder="用顿号或换行分隔章节" /></label>
      <SemesterField v-if="editingId && academic.semesters.length" v-model="destinationSemester" />
      <div class="page-actions">
        <button class="button" type="button" :disabled="saving" @click="showForm = false">取消</button>
        <button class="button button-dark" type="submit" :disabled="saving">{{ editingId ? '保存修改' : '保存课程' }}</button>
      </div>
    </form>
    <p v-if="errorMessage" class="form-error task-feedback" role="alert">{{ errorMessage }}</p>
    <p v-if="feedback" class="form-message task-feedback" role="status">{{ feedback }}</p>

    <section class="course-layout">
      <article class="panel table-panel">
        <p v-if="loading" class="empty-copy" role="status">正在读取课程…</p>
        <p v-else-if="!courses.length" class="empty-copy">{{ auth.user ? '这个学期还没有课程。' : '还没有课程。登录后可查看已保存的课程。' }}</p>
        <div v-else class="responsive-table">
          <table>
            <thead>
              <tr><th>课程</th><th>学分</th><th>考试时间</th><th>考查方式</th><th>目标成绩</th><th>复习进度</th><th>操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="course in sortedCourses" :key="course.id">
                <td>
                  <strong>{{ course.name }}</strong>
                  <small v-if="course.examScope.trim()">{{ course.examScope }}</small>
                </td>
                <td>{{ course.credit }}</td>
                <td>
                  <RouterLink
                    v-if="course.examDate"
                    class="course-exam-link"
                    :to="{ name: 'calendar', query: { date: course.examDate } }"
                    :aria-label="course.name + '，' + examScheduleLabel(course.examDate, course.examStartTime, course.examEndTime) + '，在复习日历查看'"
                  >{{ examScheduleLabel(course.examDate, course.examStartTime, course.examEndTime) }}</RouterLink>
                  <span v-else>待定</span>
                </td>
                <td>{{ course.examType }}</td>
                <td>{{ course.targetScore }}</td>
                <td>
                  <span>{{ course.progress }}%</span>
                  <div class="table-progress"><span :style="{ width: `${course.progress}%` }"></span></div>
                </td>
                <td>
                  <div class="course-row-actions">
                    <button class="button" type="button" :aria-label="'编辑 ' + course.name" :disabled="saving || deleting" @click="openForm(course)">编辑</button>
                    <button class="button button-danger-quiet" type="button" :aria-label="'删除 ' + course.name" :disabled="saving || deleting" @click="promptDelete(course)">删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>

      <aside class="summary-stack">
        <article v-if="nextExam" class="panel summary-card">
          <p class="eyebrow">最近考试</p>
          <strong>{{ nextExam.name }}</strong>
          <p>{{ examScheduleLabel(nextExam.examDate, nextExam.examStartTime, nextExam.examEndTime) }} · {{ nextExam.examType }}</p>
        </article>
        <article class="panel summary-card">
          <p class="eyebrow">总复习进度</p>
          <strong>{{ averageProgress }}%</strong>
          <div class="progress-track"><span :style="{ width: `${averageProgress}%` }"></span></div>
        </article>
      </aside>
    </section>
    <AppDialog v-model="deleteOpen" title="删除这门课程？" :busy="deleting">
      <p>「{{ deleteTarget?.name }}」将从课程列表移除。关联的待办和资料仍可查看。</p>
      <p v-if="deleteError" class="form-error" role="alert">{{ deleteError }}</p>
      <div class="dialog-actions">
        <button class="button" type="button" :disabled="deleting" autofocus @click="deleteOpen = false">取消</button>
        <button class="button button-danger" type="button" :disabled="deleting" :aria-busy="deleting" @click="removeCourse">{{ deleting ? '正在删除' : '确认删除' }}</button>
      </div>
    </AppDialog>
  </AppShell>
</template>

