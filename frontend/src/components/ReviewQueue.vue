<script setup>
import { reactive, ref, watch } from 'vue'
import { api } from '../api'

const props = defineProps({
  requests: { type: Array, required: true },
  rooms: { type: Array, required: true },
})
const emit = defineEmits(['changed', 'error'])

// What staff have typed or picked for each request, kept across board refreshes.
const drafts = reactive({})
watch(
  () => props.requests,
  (requests) => {
    for (const request of requests) {
      drafts[request.id] ??= { room: request.room_number || '', text: request.message.slice(0, 200) }
    }
  },
  { immediate: true },
)

const busy = ref(null)

async function resolve(request, action) {
  const draft = drafts[request.id]
  const body = action === 'dismiss' ? { action } : { action, room_number: draft.room || null, text: draft.text.trim() }
  const done = { task: `Task added to room ${draft.room}`, note: `Note added to room ${draft.room}`, dismiss: 'Request dismissed' }
  busy.value = request.id
  try {
    await api.resolveGuestRequest(request.id, body)
    emit('changed', done[action])
  } catch (error) {
    emit('error', error.message)
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <section class="review" aria-labelledby="review-title">
    <h2 id="review-title" class="review-title">
      {{ requests.length === 1 ? '1 guest request needs review' : `${requests.length} guest requests need review` }}
    </h2>
    <article v-for="request in requests" :key="request.id" class="review-item">
      <p class="review-message">{{ request.message }}</p>
      <p class="review-reason">{{ request.review_reason }}</p>
      <div class="review-fields">
        <select v-model="drafts[request.id].room" class="input" :aria-label="`Room for request ${request.id}`">
          <option value="">Choose a room</option>
          <option v-for="room in rooms" :key="room.number" :value="room.number">Room {{ room.number }}</option>
        </select>
        <input
          v-model="drafts[request.id].text"
          class="input"
          maxlength="200"
          :aria-label="`Task or note for request ${request.id}`"
        />
      </div>
      <div class="button-row">
        <button class="btn btn-primary btn-small" type="button" :disabled="busy === request.id" @click="resolve(request, 'task')">
          Add as task
        </button>
        <button class="btn btn-secondary btn-small" type="button" :disabled="busy === request.id" @click="resolve(request, 'note')">
          Add as note
        </button>
        <button class="btn btn-quiet btn-small" type="button" :disabled="busy === request.id" @click="resolve(request, 'dismiss')">
          Dismiss
        </button>
      </div>
    </article>
  </section>
</template>
