<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'

import { addDays, dateKey, fromDateKey, localToday, startOfWeek } from '@/utils/dates'

const props = defineProps<{ label: string; required?: boolean; initialDate?: string }>()
const value = defineModel<string>({ required: true })
const root = ref<HTMLElement>()
const trigger = ref<HTMLButtonElement>()
const open = ref(false)
const keyboardDate = ref(localToday.value)
const month = ref(localToday.value)
const id = useId()
const weekdays = ['一', '二', '三', '四', '五', '六', '日']
const fullDate = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'full' })
const monthLabel = computed(() =>
  month.value.toLocaleDateString('zh-CN', { year: 'numeric', month: 'long' }),
)
const dateLabel = computed(() => value.value
  ? fromDateKey(value.value).toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric' })
  : '选择日期',
)
const dates = computed(() => {
  const first = new Date(month.value.getFullYear(), month.value.getMonth(), 1)
  const monday = startOfWeek(first)
  return Array.from({ length: 42 }, (_, index) => addDays(monday, index))
})

function focusDate() {
  void nextTick(() => root.value?.querySelector<HTMLButtonElement>(
    `[data-calendar-date="${dateKey(keyboardDate.value)}"]`,
  )?.focus())
}

function toggle() {
  if (open.value) {
    close()
    return
  }
  const startingDate = value.value || props.initialDate
  keyboardDate.value = startingDate ? fromDateKey(startingDate) : localToday.value
  month.value = keyboardDate.value
  open.value = true
  focusDate()
}

function close(returnFocus = true) {
  if (!open.value) return
  open.value = false
  if (returnFocus) trigger.value?.focus()
}

function selectDate(selected: string) {
  value.value = selected
  close()
}

function moveMonth(offset: number) {
  month.value = new Date(month.value.getFullYear(), month.value.getMonth() + offset, 1)
  keyboardDate.value = month.value
}

function onDayKey(event: KeyboardEvent, day: Date) {
  const offsets: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }
  const offset = offsets[event.key]
  if (offset === undefined) return
  event.preventDefault()
  const next = addDays(day, offset)
  keyboardDate.value = next
  if (next.getMonth() !== month.value.getMonth()) month.value = next
  focusDate()
}

function outsideClick(event: PointerEvent) {
  if (event.target instanceof Node && !root.value?.contains(event.target)) close(false)
}

function onFocusOut(event: FocusEvent) {
  if (event.relatedTarget instanceof Node && !root.value?.contains(event.relatedTarget)) close(false)
}

watch(open, (visible) => {
  if (visible) document.addEventListener('pointerdown', outsideClick)
  else document.removeEventListener('pointerdown', outsideClick)
})
onBeforeUnmount(() => document.removeEventListener('pointerdown', outsideClick))
</script>

<template>
  <div ref="root" class="date-field" @keydown.esc.stop.prevent="close()" @focusout="onFocusOut">
    <span :id="id + '-label'" class="date-field-label">{{ props.label }}</span>
    <button
      ref="trigger"
      class="date-trigger"
      :class="{ 'date-empty': !value }"
      type="button"
      :aria-labelledby="id + '-label ' + id + '-value'"
      aria-haspopup="dialog"
      :aria-expanded="open"
      :aria-controls="open ? id + '-calendar' : undefined"
      @click="toggle"
    ><span :id="id + '-value'">{{ dateLabel }}</span></button>
    <section v-if="open" :id="id + '-calendar'" class="date-popover" role="dialog" :aria-label="props.label">
      <div class="date-popover-heading">
        <button type="button" class="date-nav" @click="moveMonth(-1)">上月</button>
        <strong aria-live="polite">{{ monthLabel }}</strong>
        <button type="button" class="date-nav" @click="moveMonth(1)">下月</button>
      </div>
      <div class="date-grid">
        <span v-for="day in weekdays" :key="day" aria-hidden="true">{{ day }}</span>
        <button
          v-for="day in dates"
          :key="dateKey(day)"
          type="button"
          class="date-day"
          :class="{ 'date-outside': day.getMonth() !== month.getMonth(), 'date-today': dateKey(day) === dateKey(localToday) }"
          :data-calendar-date="dateKey(day)"
          :aria-label="fullDate.format(day)"
          :aria-pressed="dateKey(day) === value"
          :tabindex="dateKey(day) === dateKey(keyboardDate) ? 0 : -1"
          @keydown="onDayKey($event, day)"
          @click="selectDate(dateKey(day))"
        >{{ day.getDate() }}</button>
      </div>
      <div class="date-popover-footer">
        <button v-if="!required" type="button" class="date-nav" @click="selectDate('')">清除</button>
        <button type="button" class="date-nav" @click="selectDate(dateKey(localToday))">今天</button>
      </div>
    </section>
  </div>
</template>
