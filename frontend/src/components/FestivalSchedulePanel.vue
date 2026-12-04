<template>
  <section class="festival-schedule" data-testid="festival-schedule-panel">
    <header class="panel-head">
      <div>
        <h3>有效档期与拼场占用</h3>
        <p class="page-desc">
          统筹先在此核对各舞台的有效档期；确认档期后到「展演活动」工作台打开拼场排期单申请上台位置。
        </p>
      </div>
      <div class="panel-head-actions">
        <button class="btn" type="button" data-testid="refresh-festival-slots" @click="reload">刷新档期</button>
        <RouterLink class="btn primary" to="/exhibition" data-testid="go-exhibition">
          前往展演工作台拼场
        </RouterLink>
      </div>
    </header>
    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>
    <p v-if="loading" class="page-desc">正在读取有效档期…</p>
    <SlotTimeline :slots="slots" />
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fetchFestivalSlots } from '@/api/scheduling'
import SlotTimeline from '@/components/SlotTimeline.vue'
import type { FestivalSlot } from '@/data/types'

const slots = ref<FestivalSlot[]>([])
const loading = ref(false)
const errorMessage = ref('')

async function reload() {
  loading.value = true
  errorMessage.value = ''
  try {
    slots.value = await fetchFestivalSlots()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '有效档期读取失败'
  } finally {
    loading.value = false
  }
}

onMounted(reload)
</script>

<style scoped>
.festival-schedule {
  margin-top: 28px;
  padding: 18px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
}
.panel-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
.panel-head-actions { display: flex; gap: 8px; }
.panel-head-actions .btn { text-decoration: none; display: inline-flex; align-items: center; }
</style>
