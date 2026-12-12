import { onMounted, onUnmounted, ref } from 'vue'
import { api } from './api'

// Several phones use the board at once, so it refreshes itself while the page is visible.
const REFRESH_EVERY_MS = 15000

export function useBoard() {
  const rooms = ref([])
  const cleaners = ref([])
  const reviews = ref([])
  const loaded = ref(false)
  const loadError = ref(null)

  async function refresh() {
    try {
      const [roomList, reviewList] = await Promise.all([api.rooms(), api.reviewQueue()])
      if (!cleaners.value.length) cleaners.value = await api.cleaners()
      rooms.value = roomList
      reviews.value = reviewList
      loadError.value = null
      loaded.value = true
    } catch (error) {
      loadError.value = error.message
    }
  }

  let timer
  const refreshIfVisible = () => {
    if (!document.hidden) refresh()
  }
  onMounted(() => {
    refresh()
    timer = setInterval(refreshIfVisible, REFRESH_EVERY_MS)
    document.addEventListener('visibilitychange', refreshIfVisible)
  })
  onUnmounted(() => {
    clearInterval(timer)
    document.removeEventListener('visibilitychange', refreshIfVisible)
  })

  return { rooms, cleaners, reviews, loaded, loadError, refresh }
}
