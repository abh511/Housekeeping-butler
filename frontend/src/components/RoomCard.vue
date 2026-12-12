<script setup>
import { computed } from 'vue'

const props = defineProps({ room: { type: Object, required: true } })
defineEmits(['open'])

const cleaningTask = computed(() => props.room.tasks.find((task) => task.kind === 'cleaning'))
const requestCount = computed(() => props.room.tasks.filter((task) => task.kind === 'guest_request').length)
const noteCount = computed(() => props.room.notes.length)

const detail = computed(() => {
  const { status, guest_name } = props.room
  if (status === 'occupied') return guest_name || 'Guest in room'
  if (status === 'dirty') {
    const cleaner = cleaningTask.value?.assignee
    return cleaner ? `${cleaner} assigned` : 'Awaiting assignment'
  }
  return 'Available for check-in'
})

const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`
</script>

<template>
  <button class="room-card" :class="room.status" type="button" @click="$emit('open')">
    <span class="room-top"><span>Floor {{ room.floor }}</span><span aria-hidden="true">↗</span></span>
    <span class="room-number">Room {{ room.number }}</span>
    <span class="room-detail">{{ detail }}</span>
    <span v-if="room.arriving_today || requestCount || noteCount" class="room-extras">
      <span v-if="room.arriving_today" class="arrival-badge">Arriving today</span>
      <span v-if="requestCount">{{ plural(requestCount, 'request') }}</span>
      <span v-if="noteCount">{{ plural(noteCount, 'note') }}</span>
    </span>
  </button>
</template>
