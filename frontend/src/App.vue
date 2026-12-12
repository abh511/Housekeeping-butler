<script setup>
import { computed, ref } from 'vue'
import { useBoard } from './useBoard'
import GuestRequestSheet from './components/GuestRequestSheet.vue'
import ReviewQueue from './components/ReviewQueue.vue'
import RoomCard from './components/RoomCard.vue'
import RoomSheet from './components/RoomSheet.vue'

const { rooms, cleaners, reviews, loaded, loadError, refresh } = useBoard()

const lanes = [
  { status: 'dirty', title: 'To clean', empty: 'No rooms to clean.' },
  { status: 'ready', title: 'Ready', empty: 'No rooms ready for check-in.' },
  { status: 'occupied', title: 'Occupied', empty: 'No occupied rooms.' },
]
const search = ref('')
const floor = ref('')
const active = ref('all')
const floors = computed(() => [...new Set(rooms.value.map(r => r.floor))].sort((a,b) => a-b))
const arrivals = computed(() => rooms.value.filter(r => r.arriving_today))
const pending = computed(() => arrivals.value.filter(r => r.status === 'dirty').length)
const counts = computed(() => Object.fromEntries(lanes.map(lane => [
  lane.status, rooms.value.filter(room => room.status === lane.status).length,
])))
const columns = computed(() => {
  const query = search.value.trim().toLowerCase()
  const matches = rooms.value.filter(room =>
    (!floor.value || room.floor === floor.value) &&
    (active.value !== 'arrivals' || room.arriving_today) &&
    [room.number, room.guest_name, ...room.tasks.map(t => t.assignee)].some(value =>
      String(value ?? '').toLowerCase().includes(query)),
  )
  return lanes.filter(lane => ['all', 'arrivals', lane.status].includes(active.value))
    .map(lane => ({ ...lane, rooms: matches.filter(room => room.status === lane.status) }))
})
const today = new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
function resetFilters() {
  active.value = 'all'
  floor.value = ''
  search.value = ''
}

// The open room is looked up by number, so it stays current after every refresh.
const openRoomNumber = ref(null)
const openRoom = computed(() => rooms.value.find((room) => room.number === openRoomNumber.value) ?? null)
const requestSheetOpen = ref(false)

const toast = ref(null)
let toastTimer
function showToast(message, isError = false) {
  if (!message) return
  toast.value = { message, isError }
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => (toast.value = null), isError ? 6000 : 3000)
}

async function onChanged(message) {
  await refresh()
  showToast(message)
}
const onError = (message) => showToast(message, true)
</script>

<template>
  <header class="mast"><div class="mast-inner">
    <span class="brand"><span class="monogram" aria-hidden="true">L</span> Larkspur House</span>
    <span class="desk">Front desk</span>
  </div></header>
  <main class="page">
    <section class="masthead">
      <div class="hero-copy"><p class="date">{{ today }}</p><h1>Housekeeping</h1>
        <p v-if="loaded">{{ pending ? pending + (pending === 1 ? ' arrival room needs' : ' arrival rooms need') + ' cleaning today.' : 'No arrival rooms are waiting for cleaning.' }}</p>
      </div>
    </section>
    <div v-if="loaded" class="overview" aria-label="Filter rooms by status">
      <button v-for="item in [...lanes, { status: 'arrivals', title: 'Arrivals today' }]" :key="item.status"
        :class="['metric', item.status]" :aria-pressed="active === item.status"
        @click="active = active === item.status ? 'all' : item.status">
        <span class="metric-label"><i class="dot"></i>{{ item.title }}</span>
        <strong>{{ item.status === 'arrivals' ? arrivals.length : counts[item.status] }}</strong>
      </button>
    </div>
    <div v-if="!loaded && loadError" class="load-error" role="alert">
      <p class="load-error-title">Couldn't load the board</p>
      <p class="muted">{{ loadError }}</p>
      <button class="btn btn-secondary" type="button" @click="refresh">Try again</button>
    </div>

    <template v-else>
      <p v-if="loadError" class="stale-banner" role="status">
        Couldn't refresh, so this may be out of date.
        <button class="link-button" type="button" @click="refresh">Try again</button>
      </p>

      <ReviewQueue v-if="reviews.length" :requests="reviews" :rooms="rooms" @changed="onChanged" @error="onError" />

      <div class="board-head"><div><p class="eyebrow">Front office</p><h2>Room board</h2></div>
        <button class="btn btn-primary request-action" @click="requestSheetOpen = true"><span aria-hidden="true">＋</span> Guest request <small>AI</small></button>
      </div>
      <div class="tools">
        <label class="search"><span class="lens" aria-hidden="true"></span><input type="search" v-model="search" aria-label="Search by room, guest or cleaner" placeholder="Search room, guest or cleaner" /></label>
        <select v-model="floor" aria-label="Filter by floor"><option value="">All floors</option><option v-for="f in floors" :key="f" :value="f">Floor {{ f }}</option></select>
        <button v-if="active !== 'all' || floor || search" class="link-button" @click="resetFilters">Clear filters</button>
        <span v-if="loaded" class="sync"><i></i>{{ loadError ? 'Refresh paused' : 'Auto-refresh on' }}</span>
      </div>
      <div class="board" :aria-busy="!loaded">
        <section v-for="column in columns" :key="column.status" class="column" :class="column.status" :aria-labelledby="`col-${column.status}`">
          <h2 :id="`col-${column.status}`" class="column-title">
            <span class="status-mark" :class="column.status" aria-hidden="true" />
            {{ column.title }}
            <span v-if="loaded" class="column-count">{{ column.rooms.length }}</span>
          </h2>
          <div v-if="!loaded" class="cards">
            <div v-for="n in 2" :key="n" class="room-card skeleton" aria-hidden="true" />
          </div>
          <p v-else-if="!column.rooms.length" class="empty">{{ search || floor || active === 'arrivals' ? 'No matching rooms.' : column.empty }}</p>
          <div v-else class="cards">
            <RoomCard v-for="room in column.rooms" :key="room.number" :room="room" @open="openRoomNumber = room.number" />
          </div>
        </section>
      </div>
    </template>
  </main>

  <RoomSheet
    v-if="openRoom"
    :room="openRoom"
    :cleaners="cleaners"
    @close="openRoomNumber = null"
    @changed="onChanged"
    @error="onError"
  />
  <GuestRequestSheet v-if="requestSheetOpen" :rooms="rooms" @close="requestSheetOpen = false" @changed="refresh" />

  <div class="toast-area" aria-live="polite">
    <p v-if="toast" class="toast" :class="{ error: toast.isError }">{{ toast.message }}</p>
  </div>
</template>
