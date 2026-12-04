<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'

import { getApiError } from '@/api/client'
import AppDialog from '@/components/AppDialog.vue'
import { useAcademicStore } from '@/stores/academic'
import { useAuthStore } from '@/stores/auth'
import { localToday } from '@/utils/dates'

const auth = useAuthStore()
const academic = useAcademicStore()
defineProps<{ semesterOnly?: boolean }>()

const dialogOpen = ref(false)
const mode = ref<'selection' | 'settings' | 'period'>('selection')
const saving = ref(false)
const error = ref('')
const entryYear = ref<number | ''>('')
const programYears = ref<number | ''>(4)
const examName = ref('')
const semesterInput = ref<HTMLSelectElement>()
const entryInput = ref<HTMLInputElement>()
const examInput = ref<HTMLInputElement>()
const settingsButton = ref<HTMLButtonElement>()

const heading = computed(() => ({
  selection: '学期设置',
  settings: '入学年份和学制',
  period: '添加自定义考试',
})[mode.value])
const shortLabel = computed(() => academic.activeSemester?.shortLabel ?? (
  academic.settings ? '未归档' : '学期'
))
const graduation = computed(() => entryYear.value !== '' && programYears.value !== ''
  ? entryYear.value + programYears.value
  : null,
)
const semesterSelection = computed({
  get: () => academic.activeSemester?.key ?? '',
  set: (value: string) => academic.selectSemester(value),
})
const examSelection = computed({
  get: () => academic.selection,
  set: (value: string) => academic.selectPeriod(value),
})

function showSelection() {
  mode.value = 'selection'
  error.value = ''
  void nextTick(() => (semesterInput.value ?? settingsButton.value)?.focus())
}

function openSettings() {
  const today = localToday.value
  entryYear.value = academic.settings?.entry_year ?? today.getFullYear() - (today.getMonth() < 8 ? 1 : 0)
  programYears.value = academic.settings?.program_years ?? 4
  mode.value = 'settings'
  error.value = ''
  void nextTick(() => entryInput.value?.focus())
}

function openPeriod() {
  mode.value = 'period'
  examName.value = ''
  error.value = ''
  void nextTick(() => examInput.value?.focus())
}

function openDialog() {
  dialogOpen.value = true
  if (academic.ready && !academic.settings && !academic.error) openSettings()
  else showSelection()
}

async function submit() {
  if (saving.value) return
  error.value = ''
  saving.value = true
  try {
    if (mode.value === 'settings') {
      if (entryYear.value === '' || programYears.value === '') return
      await academic.saveSettings({ entry_year: entryYear.value, program_years: programYears.value })
    } else if (mode.value === 'period') {
      if (!examName.value.trim()) return
      await academic.addPeriod(examName.value.trim())
    }
    showSelection()
  } catch (cause) {
    error.value = getApiError(cause)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <button
    v-if="auth.user"
    class="header-semester"
    type="button"
    aria-haspopup="dialog"
    :aria-expanded="dialogOpen"
    :aria-label="'学期设置：' + shortLabel + (!semesterOnly && academic.activePeriod ? '，' + academic.activePeriod.name : '')"
    @click="openDialog"
  >{{ shortLabel }}</button>

  <Teleport to="body">
    <AppDialog v-if="auth.user" v-model="dialogOpen" :title="heading" :busy="saving">
      <div v-if="mode === 'selection'" class="dialog-form">
        <p v-if="!academic.ready" class="empty-copy academic-dialog-note" role="status">正在读取学期…</p>
        <template v-else-if="academic.error">
          <p class="form-error academic-dialog-note" role="alert">学期加载失败。{{ academic.error }}</p>
          <button class="button academic-settings-action" type="button" @click="academic.reload()">重试</button>
        </template>
        <template v-else-if="academic.settings">
          <label>学期
            <select ref="semesterInput" v-model="semesterSelection" autofocus>
              <option value="">未归档</option>
              <option v-for="semester in academic.semesters" :key="semester.key" :value="semester.key">{{ semester.label }}</option>
            </select>
          </label>
          <label v-if="academic.activeSemester && !semesterOnly">考试
            <select v-model="examSelection">
              <option v-for="period in academic.activeSemester.periods" :key="period.id" :value="period.id">{{ period.name }}</option>
            </select>
          </label>
          <p class="empty-copy academic-dialog-note">{{ academic.settings.entry_year }} 年入学 · 预计 {{ academic.settings.entry_year + academic.settings.program_years }} 年毕业</p>
        </template>
        <div class="dialog-actions">
          <button v-if="academic.ready && !academic.error" ref="settingsButton" class="button" type="button" @click="openSettings">{{ academic.settings ? '学籍设置' : '设置入学年份' }}</button>
          <button v-if="academic.activeSemester && !semesterOnly" class="button" type="button" @click="openPeriod">添加自定义考试</button>
          <button class="button button-dark" type="button" @click="dialogOpen = false">完成</button>
        </div>
      </div>

      <form v-else class="dialog-form" @submit.prevent="submit">
        <template v-if="mode === 'settings'">
          <label>入学年份<input ref="entryInput" v-model.number="entryYear" type="number" min="1900" max="2200" required autofocus /></label>
          <label>学制（年）<input v-model.number="programYears" type="number" min="1" max="8" required /></label>
          <p v-if="graduation" class="empty-copy academic-dialog-note">预计 {{ graduation }} 年毕业。</p>
        </template>
        <template v-else>
          <p class="empty-copy academic-dialog-note">{{ academic.activeSemester?.label }}</p>
          <label>考试名称<input ref="examInput" v-model="examName" maxlength="40" placeholder="例如：期中考试" required autofocus /></label>
        </template>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        <div class="dialog-actions">
          <button class="button" type="button" :disabled="saving" @click="showSelection">返回</button>
          <button class="button button-dark" type="submit" :disabled="saving" :aria-busy="saving">{{ saving ? '正在保存' : '保存' }}</button>
        </div>
      </form>
    </AppDialog>
  </Teleport>
</template>
