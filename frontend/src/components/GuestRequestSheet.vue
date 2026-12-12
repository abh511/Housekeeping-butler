<script setup>
import { ref } from 'vue'
import { api } from '../api'
import BottomSheet from './BottomSheet.vue'

const props = defineProps({ rooms: { type: Array, required: true } })
const emit = defineEmits(['close', 'changed'])

const message = ref('')
const roomNumber = ref('')
const sending = ref(false)
const error = ref(null)
const result = ref(null)

async function send() {
  const text = message.value.trim()
  if (!text) {
    error.value = "Type the guest's request first."
    return
  }
  sending.value = true
  error.value = null
  try {
    result.value = await api.submitGuestRequest(text, roomNumber.value)
    emit('changed')
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}

function useExample() {
  const occupied = props.rooms.filter(room => room.status === 'occupied')
  const exampleRoom = occupied.find(room => room.number === '102') || occupied[0]
  if (!roomNumber.value && exampleRoom) roomNumber.value = exampleRoom.number
  message.value = 'Please bring towels and a dinner menu, and please skip cleaning today.'
}

function startAgain() {
  result.value = null
  message.value = ''
  roomNumber.value = ''
}
</script>

<template>
  <BottomSheet label="New guest request" @close="emit('close')">
    <template #header>
      <h2 class="sheet-title">New guest request</h2>
    </template>

    <form v-if="!result" class="sheet-section" @submit.prevent="send">
      <p class="muted">
        Paste the guest’s own words. AI turns requests into room tasks and notes. Unclear requests go to staff review. In offline demo mode, common requests use local rules.
      </p>
      <label class="field-label" for="request-room">Room</label>
      <select id="request-room" v-model="roomNumber" class="input">
        <option value="">Taken from the message</option>
        <option v-for="room in rooms" :key="room.number" :value="room.number">Room {{ room.number }}</option>
      </select>
      <label class="field-label" for="request-message">Message</label>
      <textarea
        id="request-message"
        v-model="message"
        class="input"
        rows="4"
        maxlength="500"
        placeholder="Can I have extra towels, and please skip cleaning today. Room 101"
      />
      <button v-if="!message" class="link-button" type="button" @click="useExample">Try the towels and dinner menu example</button>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <button class="btn btn-primary btn-block" type="submit" :disabled="sending">
        {{ sending ? 'Reading the request…' : 'Add to board' }}
      </button>
    </form>

    <div v-else class="sheet-section" role="status">
      <template v-if="result.status === 'processed'">
        <p class="result-title">Added to room {{ result.room_number }}</p>
        <ul class="item-list">
          <li v-for="task in result.tasks" :key="`t${task.id}`">
            <span><span class="kind">Task</span>{{ task.description }}</span>
          </li>
          <li v-for="note in result.notes" :key="`n${note.id}`">
            <span><span class="kind">Note</span>{{ note.text }}</span>
          </li>
        </ul>
      </template>
      <template v-else>
        <p class="result-title">Sent to review</p>
        <p class="muted">{{ result.review_reason }} A member of staff will pick it up from the board.</p>
      </template>
      <div class="button-row">
        <button class="btn btn-secondary" type="button" @click="startAgain">Add another</button>
        <button class="btn btn-primary" type="button" @click="emit('close')">Done</button>
      </div>
    </div>
  </BottomSheet>
</template>
