<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import { getApiError } from '@/api/client'
import { deleteGrade, fetchGrades, saveGrade } from '@/api/grades'
import AppDialog from '@/components/AppDialog.vue'
import AppShell from '@/components/AppShell.vue'
import PageHeading from '@/components/PageHeading.vue'
import PeriodField from '@/components/PeriodField.vue'
import { useAcademicStore } from '@/stores/academic'
import { useAuthStore } from '@/stores/auth'
import { useGuestStore } from '@/stores/guest'
import type { GradeItem } from '@/types'

const auth = useAuthStore()
const academic = useAcademicStore()
const guest = useGuestStore()
const accountGrades = ref<GradeItem[]>([])
const grades = computed(() => auth.user ? accountGrades.value : guest.grades)
const editingId = ref<string>()
const dialogOpen = ref(false)
const deleteOpen = ref(false)
const deleteTarget = ref<GradeItem>()
const deleting = ref(false)
const deleteError = ref('')
const loading = ref(false)
const reloadGrades = ref(0)
const saving = ref(false)
const pageError = ref('')
const formError = ref('')
const feedback = ref('')
const examScoreLabel = computed(() => academic.activePeriod?.is_final === false ? '考试成绩' : '期末成绩')
type NumericField = number | ''
const draft = reactive({
  courseName: '',
  credit: '' as NumericField,
  regularScore: '' as NumericField,
  finalScore: '' as NumericField,
  totalScore: '' as NumericField,
  gradePoint: '' as NumericField,
  periodId: '',
})

const totalCredits = computed(() => grades.value.reduce((sum, item) => sum + item.credit, 0))
const weightedAverage = computed(() => {
  if (!totalCredits.value) return '—'
  const total = grades.value.reduce((sum, item) => sum + item.totalScore * item.credit, 0)
  return (total / totalCredits.value).toFixed(1)
})
const gpa = computed(() => {
  if (!totalCredits.value) return '—'
  const points = grades.value.reduce((sum, item) => {
    const gradePoint = item.gradePoint ?? Math.min(4, Math.max(0, (item.totalScore - 50) / 10))
    return sum + gradePoint * item.credit
  }, 0)
  return (points / totalCredits.value).toFixed(2)
})

watch([() => auth.user?.id, () => academic.ready, () => academic.queryPeriod, reloadGrades], async ([userId, ready, period], _, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  accountGrades.value = []
  dialogOpen.value = false
  deleteOpen.value = false
  pageError.value = ''
  feedback.value = ''
  loading.value = Boolean(userId)
  if (!userId || !ready) return
  try {
    const result = await fetchGrades(period)
    if (current) accountGrades.value = result
  } catch (error) {
    if (current) pageError.value = getApiError(error)
  } finally {
    if (current) loading.value = false
  }
}, { immediate: true })

function openGrade(grade?: GradeItem) {
  editingId.value = grade?.id
  Object.assign(draft, {
    courseName: grade?.courseName ?? '',
    credit: grade?.credit ?? '',
    regularScore: grade?.regularScore ?? '',
    finalScore: grade?.finalScore ?? '',
    totalScore: grade?.totalScore ?? '',
    gradePoint: grade?.gradePoint ?? '',
    periodId: grade ? (grade.periodId ?? '') : (academic.periodId ?? ''),
  })
  formError.value = ''
  feedback.value = ''
  dialogOpen.value = true
}

async function submitGrade() {
  if (saving.value || draft.credit === '' || draft.totalScore === '') return
  const courseName = draft.courseName.trim()
  if (!courseName) {
    formError.value = '请输入课程名称。'
    return
  }
  const userId = auth.user?.id
  const visiblePeriod = academic.periodId
  const id = editingId.value
  const fields = {
    courseName,
    credit: draft.credit,
    regularScore: draft.regularScore === '' ? null : draft.regularScore,
    finalScore: draft.finalScore === '' ? null : draft.finalScore,
    totalScore: draft.totalScore,
    gradePoint: draft.gradePoint === '' ? null : draft.gradePoint,
    periodId: draft.periodId || null,
  }
  formError.value = ''
  saving.value = true
  try {
    const grade = userId ? await saveGrade(fields, id) : { ...fields, id: id ?? crypto.randomUUID() }
    if (auth.user?.id !== userId || academic.periodId !== visiblePeriod) return
    const index = grades.value.findIndex((item) => item.id === grade.id)
    if (userId && grade.periodId !== visiblePeriod) {
      if (index !== -1) grades.value.splice(index, 1)
      feedback.value = '成绩已移到所选考试分类。'
    } else if (index === -1) grades.value.push(grade)
    else grades.value[index] = grade
    dialogOpen.value = false
  } catch (error) {
    if (auth.user?.id === userId && academic.periodId === visiblePeriod) formError.value = getApiError(error)
  } finally {
    saving.value = false
  }
}

function promptDelete(grade: GradeItem) {
  deleteTarget.value = grade
  deleteError.value = ''
  feedback.value = ''
  deleteOpen.value = true
}

async function removeGrade() {
  const grade = deleteTarget.value
  if (!grade || deleting.value) return

  const userId = auth.user?.id
  deleting.value = true
  deleteError.value = ''
  try {
    if (userId) await deleteGrade(grade.id)
    if (auth.user?.id !== userId) return

    const index = grades.value.findIndex((item) => item.id === grade.id)
    if (index !== -1) grades.value.splice(index, 1)
    // A list request already in flight may still contain the deleted grade.
    if (userId && loading.value) reloadGrades.value += 1
    deleteOpen.value = false
    deleteTarget.value = undefined
  } catch (error) {
    if (deleteOpen.value && auth.user?.id === userId) deleteError.value = getApiError(error)
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <AppShell academic>
    <PageHeading title="成绩分析" description="记录课程成绩，自动计算加权平均分与绩点。">
      <template #actions>
        <button class="button button-primary" type="button" :disabled="!auth.initialized || loading || saving || deleting" @click="openGrade()">添加成绩</button>
      </template>
    </PageHeading>
    <p v-if="pageError" class="form-error task-feedback" role="alert">{{ pageError }}</p>
    <p v-if="feedback" class="form-message task-feedback" role="status">{{ feedback }}</p>

    <section class="metric-grid">
      <article class="panel metric-card"><p>加权平均分</p><strong>{{ weightedAverage }}</strong><span>按课程学分计算</span></article>
      <article class="panel metric-card"><p>当前 GPA</p><strong>{{ gpa }}</strong><span>优先使用手动录入的绩点，留空时按 4.0 制估算</span></article>
      <article class="panel metric-card"><p>已录入学分</p><strong>{{ totalCredits }}</strong><span>共 {{ grades.length }} 门课程</span></article>
    </section>

    <section class="panel table-panel grade-table">
      <div class="panel-heading"><h2>课程成绩</h2></div>
      <p v-if="loading" class="empty-copy" role="status">正在加载成绩…</p>
      <p v-else-if="!grades.length" class="empty-copy">还没有成绩，点击「添加成绩」录入。</p>
      <div v-else class="responsive-table">
        <table>
          <thead><tr><th>课程</th><th>学分</th><th>平时成绩</th><th>{{ examScoreLabel }}</th><th>总成绩</th><th>录入绩点</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="item in grades" :key="item.id">
              <td>{{ item.courseName }}</td><td>{{ item.credit }}</td><td>{{ item.regularScore ?? '—' }}</td><td>{{ item.finalScore ?? '—' }}</td><td>{{ item.totalScore }}</td><td>{{ item.gradePoint ?? '—' }}</td>
              <td>
                <div class="table-row-actions">
                  <button class="button" type="button" :aria-label="'编辑 ' + item.courseName" :disabled="saving || deleting" @click="openGrade(item)">编辑</button>
                  <button class="button button-danger-quiet" type="button" :aria-label="'删除 ' + item.courseName" :disabled="saving || deleting" @click="promptDelete(item)">删除</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <AppDialog v-model="dialogOpen" :title="editingId ? '编辑成绩' : '添加成绩'" :busy="saving">
      <form class="dialog-form grade-form" @submit.prevent="submitGrade">
        <label class="grade-course">课程名称<input v-model="draft.courseName" maxlength="120" required autofocus /></label>
        <label>学分<input v-model.number="draft.credit" type="number" min="0" max="30" step="0.01" required /></label>
        <label>总成绩<input v-model.number="draft.totalScore" type="number" min="0" max="100" step="0.01" required /></label>
        <label>平时成绩（选填）<input v-model.number="draft.regularScore" type="number" min="0" max="100" step="0.01" /></label>
        <label>{{ examScoreLabel }}（选填）<input v-model.number="draft.finalScore" type="number" min="0" max="100" step="0.01" /></label>
        <label>绩点（选填）<input v-model.number="draft.gradePoint" type="number" min="0" max="5" step="0.01" /></label>
        <PeriodField v-if="editingId && academic.semesters.length" v-model="draft.periodId" class="grade-course" />
        <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
        <p v-else-if="!auth.user" class="empty-copy">游客成绩保留到本次预览结束。</p>
        <div class="dialog-actions">
          <button class="button" type="button" :disabled="saving" @click="dialogOpen = false">取消</button>
          <button class="button button-dark" type="submit" :disabled="saving">{{ saving ? '正在保存' : '保存成绩' }}</button>
        </div>
      </form>
    </AppDialog>

    <AppDialog v-model="deleteOpen" title="删除这条成绩？" :busy="deleting">
      <p>确认删除「{{ deleteTarget?.courseName }}」的成绩记录？</p>
      <p v-if="deleteError" class="form-error" role="alert">{{ deleteError }}</p>
      <div class="dialog-actions">
        <button class="button" type="button" :disabled="deleting" autofocus @click="deleteOpen = false">取消</button>
        <button class="button button-danger" type="button" :disabled="deleting" :aria-busy="deleting" @click="removeGrade">{{ deleting ? '正在删除' : '确认删除' }}</button>
      </div>
    </AppDialog>
  </AppShell>
</template>

