<template>
  <div class="table-scroll slot-board">
    <table class="data-table">
      <thead>
        <tr>
          <th>舞台</th>
          <th>有效档期</th>
          <th>来源节庆</th>
          <th>占用情况</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(slot, index) in slots" :key="`${slot.stage}-${slot.start}-${index}`" :data-testid="`slot-${index}`">
          <td>{{ slot.stage }}</td>
          <td>{{ slot.start }} 至 {{ slot.end }}</td>
          <td>{{ slot.festival_name }}</td>
          <td>
            <span v-if="!slot.locked" class="badge badge-free">可申请</span>
            <div v-else class="occupied-list">
              <span v-for="item in slot.occupied_by" :key="item.sheet_id" class="badge badge-locked">
                {{ item.exhibition_name }}（{{ item.slot }}）
              </span>
            </div>
          </td>
        </tr>
        <tr v-if="!slots.length">
          <td colspan="4" class="empty-state">暂无已确认节庆的有效档期，请先在民俗节庆模块安排并确认节庆。</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup lang="ts">
import type { FestivalSlot } from '@/data/types'

defineProps<{ slots: FestivalSlot[] }>()
</script>

<style scoped>
.slot-board { margin-bottom: 18px; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; white-space: nowrap; }
.badge-free { background: #dce9cc; color: #2c5530; }
.badge-locked { background: #f4e4d4; color: #8a4b12; margin: 2px 4px 2px 0; }
.occupied-list { display: flex; flex-wrap: wrap; gap: 4px; }
</style>
