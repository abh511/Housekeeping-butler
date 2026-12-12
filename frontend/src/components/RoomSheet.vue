<script setup>
import { computed, ref } from 'vue'
import { api } from '../api'
import BottomSheet from './BottomSheet.vue'

const props = defineProps({
  room: { type: Object, required: true },
  cleaners: { type: Array, required: true },
})
const emit = defineEmits(['close', 'changed', 'error'])

const busy = ref(null)
const guestName = ref('')

const cleaningTask = computed(() => props.room.tasks.find((task) => task.kind === 'cleaning'))
const guestRequests = computed(() => props.room.tasks.filter((task) => task.kind === 'guest_request'))

const summary = computed(() => {
  const { status, guest_name } = props.room
  if (status === 'occupied') return guest_name ? `Occupied by ${guest_name}` : 'Occupied'
  if (status === 'dirty') return 'Needs cleaning'
  return 'Ready for the next guest'
})

// Runs one action, then tells the board what changed (or what went wrong).
async function run(key, action, doneMessage) {
  busy.value = key
  try {
    await action()
    emit('changed', doneMessage)
  } catch (error) {
    emit('error', error.message)
  } finally {
    busy.value = null
  }
}

function checkOut() {
  run('check-out', () => api.checkOut(props.room.number), `Room ${props.room.number} checked out`)
}

function checkIn() {
  const name = guestName.value.trim()
  run('check-in', () => api.checkIn(props.room.number, name), `Room ${props.room.number} checked in`)
}

function toggleCleaner(name) {
  const task = cleaningTask.value
  const assignee = task.assignee === name ? null : name
  const message = assignee ? `${assignee} assigned to room ${props.room.number}` : 'Cleaner removed'
  run(`assign-${name}`, () => api.assign(task.id, assignee), message)
}

function markCleaned() {
  run('clean', () => api.completeTask(cleaningTask.value.id), `Room ${props.room.number} is ready`)
}

function completeRequest(task) {
  run(`task-${task.id}`, () => api.completeTask(task.id), `Done: ${task.description}`)
}

function dismissNote(note) {
  run(`note-${note.id}`, () => api.dismissNote(note.id), 'Note dismissed')
}
</script>

<template>
  <BottomSheet :label="`Room ${room.number}`" @close="emit('close')">
    <template #header>
      <div class="plate" :class="room.status">
        <h2 class="plate-number">{{ room.number }}</h2>
        <div>
          <p class="plate-summary">{{ summary }}</p>
          <p class="plate-meta">
            Floor {{ room.floor }}<template v-if="room.arriving_today">, guest arriving today</template>
          </p>
        </div>
      </div>
    </template>

    <section v-if="room.status === 'occupied'" class="sheet-section">
      <button class="btn btn-primary btn-block" type="button" :disabled="!!busy" @click="checkOut">
        {{ busy === 'check-out' ? 'Checking out…' : 'Check out guest' }}
      </button>
    </section>

    <section v-else-if="room.status === 'dirty'" class="sheet-section">
      <template v-if="cleaningTask">
        <p id="cleaner-label" class="field-label">Cleaner</p>
        <div class="chips" role="group" aria-labelledby="cleaner-label">
          <button
            v-for="name in cleaners"
            :key="name"
            class="chip"
            type="button"
            :aria-pressed="cleaningTask.assignee === name"
            :disabled="!!busy"
            @click="toggleCleaner(name)"
          >
            {{ name }}
          </button>
        </div>
        <button class="btn btn-primary btn-block" type="button" :disabled="!!busy" @click="markCleaned">
          {{ busy === 'clean' ? 'Saving…' : 'Mark cleaned' }}
        </button>
      </template>
      <p v-else class="muted">This room has no open cleaning task.</p>
    </section>

    <form v-else class="sheet-section" @submit.prevent="checkIn">
      <label class="field-label" for="guest-name">Guest name (optional)</label>
      <input id="guest-name" v-model="guestName" class="input" maxlength="80" autocomplete="off" />
      <button class="btn btn-primary btn-block" type="submit" :disabled="!!busy">
        {{ busy === 'check-in' ? 'Checking in…' : 'Check in guest' }}
      </button>
    </form>

    <section v-if="guestRequests.length" class="sheet-section">
      <h3 class="sheet-subtitle">Guest requests</h3>
      <ul class="item-list">
        <li v-for="task in guestRequests" :key="task.id">
          <span>{{ task.description }}</span>
          <button class="btn btn-secondary btn-small" type="button" :disabled="!!busy" @click="completeRequest(task)">
            Done
          </button>
        </li>
      </ul>
    </section>

    <section v-if="room.notes.length" class="sheet-section">
      <h3 class="sheet-subtitle">Notes</h3>
      <ul class="item-list">
        <li v-for="note in room.notes" :key="note.id">
          <span>{{ note.text }}</span>
          <button class="btn btn-quiet btn-small" type="button" :disabled="!!busy" @click="dismissNote(note)">
            Dismiss
          </button>
        </li>
      </ul>
    </section>
  </BottomSheet>
</template>
