<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiError } from '@/api/client'
import {
  deleteMaterial,
  fetchMaterial,
  fetchMaterialNote,
  fetchMaterials,
  moveMaterial,
  reprocessMaterial,
  uploadMaterial,
  type GeneratedNote,
  type Material,
} from '@/api/materials'
import AppDialog from '@/components/AppDialog.vue'
import AppShell from '@/components/AppShell.vue'
import PageHeading from '@/components/PageHeading.vue'
import SemesterField from '@/components/SemesterField.vue'
import { useAcademicStore } from '@/stores/academic'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const academic = useAcademicStore()
const materials = ref<Material[]>([])
const selectedId = ref('')
const note = ref<GeneratedNote | null>(null)
const uploading = ref(false)
const loading = ref(false)
const processing = ref(false)
const errorMessage = ref('')
const confirmDelete = ref(false)
const deleteTarget = ref<Material | null>(null)
const deleting = ref(false)
const deleteError = ref('')
const moveOpen = ref(false)
const destination = ref('')
const moving = ref(false)
const moveError = ref('')
const feedback = ref('')
let pollingTimer: number | undefined
let selectionRequest = 0

const selectedMaterial = computed(() => materials.value.find((item) => item.id === selectedId.value) ?? null)

const statusText: Record<string, string> = {
  uploading: '正在上传',
  queued: '等待处理',
  processing: '正在读取',
  completed: '已生成笔记',
  failed: '处理失败',
}

function formatSize(bytes: number) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))}KB`
  return `${(bytes / 1024 / 1024).toFixed(1)}MB`
}

function stopPolling() {
  if (pollingTimer) window.clearTimeout(pollingTimer)
  pollingTimer = undefined
}

async function loadNote(material: Material) {
  stopPolling()
  const request = ++selectionRequest
  selectedId.value = material.id
  note.value = null
  errorMessage.value = ''
  processing.value = material.status === 'queued' || material.status === 'processing'
  if (processing.value) {
    void pollMaterial(material.id, request)
    return
  }
  if (material.status === 'completed') {
    try {
      const result = await fetchMaterialNote(material.id)
      if (request === selectionRequest) note.value = result
    } catch (error) {
      if (request === selectionRequest) errorMessage.value = getApiError(error)
    }
  } else if (material.status === 'failed') {
    errorMessage.value = material.error_message || '资料处理失败'
  }
}

async function pollMaterial(materialId: string, request: number, attempts = 0) {
  try {
    const updated = await fetchMaterial(materialId)
    if (request !== selectionRequest) return
    const index = materials.value.findIndex((item) => item.id === materialId)
    if (index >= 0) materials.value[index] = updated
    if (updated.status === 'completed') {
      processing.value = false
      await loadNote(updated)
      return
    }
    if (updated.status === 'failed') {
      processing.value = false
      errorMessage.value = updated.error_message || '资料处理失败'
      return
    }
    if (attempts < 30) {
      pollingTimer = window.setTimeout(() => void pollMaterial(materialId, request, attempts + 1), 1000)
    } else {
      processing.value = false
      errorMessage.value = '处理时间较长，可以稍后回到此页面查看。'
    }
  } catch (error) {
    if (request !== selectionRequest) return
    processing.value = false
    errorMessage.value = getApiError(error)
  }
}

async function handleFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  const userId = auth.user?.id
  const semester = academic.semesterId
  const isCurrent = () => auth.user?.id === userId && academic.semesterId === semester
  if (!file || !userId || uploading.value || loading.value) return
  uploading.value = true
  errorMessage.value = ''
  try {
    const material = await uploadMaterial(file, semester)
    if (!isCurrent()) return
    if (!materials.value.some((item) => item.id === material.id)) materials.value.unshift(material)
    void loadNote(material)
  } catch (error) {
    if (isCurrent()) errorMessage.value = getApiError(error)
  } finally {
    uploading.value = false
  }
}

async function regenerateNote() {
  const id = selectedMaterial.value?.id
  if (!id || processing.value) return
  const request = ++selectionRequest
  processing.value = true
  note.value = null
  errorMessage.value = ''
  try {
    const updated = await reprocessMaterial(id)
    const index = materials.value.findIndex((item) => item.id === updated.id)
    if (index >= 0) materials.value[index] = updated
    if (request === selectionRequest) void loadNote(updated)
  } catch (error) {
    if (request !== selectionRequest) return
    processing.value = false
    errorMessage.value = getApiError(error)
  }
}

function promptDelete(material: Material) {
  deleteTarget.value = material
  deleteError.value = ''
  confirmDelete.value = true
}

function removeFromList(id: string) {
  materials.value = materials.value.filter((item) => item.id !== id)
  if (selectedId.value !== id) return
  const first = materials.value[0]
  if (first) {
    void loadNote(first)
    return
  }
  stopPolling()
  selectionRequest++
  selectedId.value = ''
  processing.value = false
  note.value = null
  errorMessage.value = ''
}

async function removeSelectedMaterial() {
  const id = deleteTarget.value?.id
  const userId = auth.user?.id
  const semester = academic.semesterId
  if (!id || !userId || deleting.value) return
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteMaterial(id)
    if (auth.user?.id !== userId || academic.semesterId !== semester) return
    removeFromList(id)
    confirmDelete.value = false
    deleteTarget.value = null
  } catch (error) {
    if (auth.user?.id === userId && academic.semesterId === semester) deleteError.value = getApiError(error)
  } finally {
    deleting.value = false
  }
}

function promptMove() {
  destination.value = academic.semesterId ?? ''
  moveError.value = ''
  moveOpen.value = true
}

async function fileInSemester() {
  const id = selectedMaterial.value?.id
  const user = auth.user?.id
  const source = academic.semesterId
  const target = destination.value || null
  if (!id || !user || target === source || moving.value) return
  moving.value = true
  moveError.value = ''
  try {
    await moveMaterial(id, target)
    if (auth.user?.id !== user || academic.semesterId !== source) return
    removeFromList(id)
    moveOpen.value = false
    feedback.value = '资料和笔记已移到所选学期。'
  } catch (error) {
    if (auth.user?.id === user && academic.semesterId === source) moveError.value = getApiError(error)
  } finally {
    moving.value = false
  }
}

watch([() => auth.user?.id, () => academic.ready, () => academic.semesterId], async ([userId, ready, semester], _, onCleanup) => {
  let current = true
  onCleanup(() => { current = false })
  stopPolling()
  selectionRequest++
  materials.value = []
  selectedId.value = ''
  note.value = null
  processing.value = false
  errorMessage.value = ''
  feedback.value = ''
  confirmDelete.value = false
  moveOpen.value = false
  deleteTarget.value = null
  loading.value = Boolean(userId)
  if (!userId || !ready) return
  try {
    const result = await fetchMaterials(semester)
    if (!current) return
    // Preserve files uploaded while the initial request was in flight.
    const known = new Set(materials.value.map((item) => item.id))
    materials.value.push(...result.filter((item) => !known.has(item.id)))
    const first = materials.value[0]
    if (first && !selectedId.value) void loadNote(first)
  } catch (error) {
    if (current) errorMessage.value = getApiError(error)
  } finally {
    if (current) loading.value = false
  }
}, { immediate: true })

onBeforeUnmount(() => {
  stopPolling()
  selectionRequest++
})
</script>

<template>
  <AppShell academic="semester">
    <PageHeading title="资料笔记" description="读取 PDF、PPTX、DOCX 与文本资料，生成带来源位置的结构化笔记。">
      <template #actions>
        <label v-if="auth.user" class="button button-primary file-button" :class="{ disabled: uploading || loading }">
          {{ uploading ? '正在上传' : '上传资料' }}
          <input type="file" accept=".pdf,.pptx,.docx,.txt,.md" :disabled="uploading || loading" @change="handleFile" />
        </label>
        <RouterLink v-else class="button button-primary" to="/login">登录后上传</RouterLink>
      </template>
    </PageHeading>

    <p v-if="!auth.user && auth.initialized" class="notes-intro">登录后，资料和笔记会保存在你的独立账户中。</p>
    <p v-if="errorMessage" class="form-error notes-feedback">{{ errorMessage }}</p>
    <p v-if="feedback" class="form-message notes-feedback" role="status">{{ feedback }}</p>

    <section class="notes-layout">
      <aside class="panel document-list">
        <p class="eyebrow">课程资料</p>
        <p v-if="loading" class="empty-copy" role="status">正在读取资料…</p>
        <p v-else-if="!materials.length" class="empty-copy">当前学期还没有资料。支持 PDF、PPTX、DOCX、TXT，单个文件最大 25MB。</p>
        <div v-for="material in materials" :key="material.id" class="document-card">
          <button class="document-select" type="button" :aria-pressed="selectedId === material.id" @click="loadNote(material)">
            <strong>{{ material.original_name }}</strong>
            <span>{{ formatSize(material.size_bytes) }} · {{ statusText[material.status] }}</span>
          </button>
          <button class="document-remove" type="button" :aria-label="'删除资料 ' + material.original_name" title="删除资料" @click="promptDelete(material)">×</button>
        </div>
      </aside>

      <article class="panel note-editor">
        <div class="panel-heading">
          <div>
            <p class="eyebrow">{{ selectedMaterial?.original_name ?? '选择一份资料' }}</p>
            <h2>{{ note?.title ?? (processing ? '正在整理笔记' : '资料内容会显示在这里') }}</h2>
          </div>
          <div v-if="selectedMaterial" class="notes-actions">
            <button v-if="academic.semesters.length" class="button" type="button" @click="promptMove">移动到学期</button>
            <button class="button button-dark" type="button" :disabled="processing" @click="regenerateNote">
              {{ processing ? '正在生成' : '重新生成' }}
            </button>
          </div>
        </div>

        <div v-if="processing" class="note-processing">
          <span></span><p>正在提取文字、识别来源位置并整理章节，请稍候。</p>
        </div>
        <div v-else-if="!note" class="note-placeholder">
          <p>{{ selectedMaterial?.status === 'failed' ? '这份资料暂时无法处理，请查看错误信息或重新生成。' : '上传或选择一份已完成处理的资料。' }}</p>
        </div>
        <template v-else>
          <section class="note-summary">
            <h3>内容摘要</h3>
            <p>{{ note.summary }}</p>
          </section>
          <section v-for="(section, index) in note.content.sections" :id="`note-section-${index}`" :key="`${section.title}-${index}`">
            <h3>{{ section.title }}</h3>
            <p v-for="paragraph in section.content" :key="paragraph">{{ paragraph }}</p>
            <span class="source-tag">来源：{{ section.source }}</span>
          </section>
          <section>
            <h3>复习清单</h3>
            <ul class="review-checklist"><li v-for="item in note.content.review_checklist" :key="item">{{ item }}</li></ul>
          </section>
        </template>
      </article>

      <aside class="panel note-outline">
        <p class="eyebrow">笔记目录</p>
        <a v-for="(section, index) in note?.content.sections ?? []" :key="section.title" :href="`#note-section-${index}`">
          {{ index + 1 }}. {{ section.title }}
        </a>
        <p v-if="!note" class="empty-copy">生成完成后展示章节目录。</p>
      </aside>
    </section>
    <AppDialog v-model="confirmDelete" title="删除这份资料？" :busy="deleting">
      <p class="document-delete-name">{{ deleteTarget?.original_name }}</p>
      <p>上传的原文件、提取文字和生成的笔记会一并删除，无法恢复。</p>
      <p v-if="deleteError" class="form-error" role="alert">{{ deleteError }}</p>
      <div class="dialog-actions">
        <button class="button" type="button" :disabled="deleting" autofocus @click="confirmDelete = false">取消</button>
        <button class="button button-dark" type="button" :disabled="deleting" :aria-busy="deleting" @click="removeSelectedMaterial">{{ deleting ? '正在删除' : '确认删除' }}</button>
      </div>
    </AppDialog>
    <AppDialog v-model="moveOpen" title="移动资料到其他学期" :busy="moving">
      <form class="dialog-form" @submit.prevent="fileInSemester">
        <SemesterField v-model="destination" />
        <p v-if="moveError" class="form-error" role="alert">{{ moveError }}</p>
        <div class="dialog-actions">
          <button class="button" type="button" :disabled="moving" @click="moveOpen = false">取消</button>
          <button class="button button-dark" type="submit" :disabled="moving || destination === (academic.semesterId ?? '')">{{ moving ? '正在移动' : '确认移动' }}</button>
        </div>
      </form>
    </AppDialog>
  </AppShell>
</template>
