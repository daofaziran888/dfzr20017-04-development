<template>
  <section class="scheduling-panel" data-testid="scheduling-panel">
    <header class="panel-head">
      <div>
        <h3>拼场排期单</h3>
        <p class="page-desc">
          先从民俗节庆视图取得有效档期，再持已确认可到场的成员名单提交拼场申请；
          同一舞台同一档期只生成一张排期单，锁定后未排上的班次仍可留草稿另报。
        </p>
      </div>
      <button class="btn" type="button" data-testid="refresh-scheduling" @click="reload">刷新排期</button>
    </header>

    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>

    <h4 class="panel-subtitle">① 节庆有效档期</h4>
    <p v-if="loadingSlots" class="page-desc">正在读取有效档期…</p>
    <SlotTimeline :slots="slots" />

    <h4 class="panel-subtitle">② 提交拼场申请</h4>
    <form class="apply-form" @submit.prevent="submitApplication">
      <label>
        <span>舞台</span>
        <input v-model="form.舞台" data-testid="apply-stage" placeholder="如：望月台" required />
      </label>
      <label>
        <span>开始时刻</span>
        <input v-model="form.开始时刻" data-testid="apply-start" placeholder="YYYY-MM-DD HH:MM" required />
      </label>
      <label>
        <span>结束时刻</span>
        <input v-model="form.结束时刻" data-testid="apply-end" placeholder="YYYY-MM-DD HH:MM" required />
      </label>
      <label>
        <span>关联展演活动</span>
        <select v-model="form.展演活动ID" data-testid="apply-exhibition" required>
          <option value="" disabled>选择原班活动方案</option>
          <option v-for="exhibition in exhibitions" :key="String(exhibition.id)" :value="String(exhibition.id)">
            {{ exhibition.活动名称 }}（{{ exhibition.参与传承人 || '未登记传承人' }}）
          </option>
        </select>
      </label>
      <label>
        <span>申请统筹</span>
        <input v-model="form.申请统筹" data-testid="apply-applicant" placeholder="如：统筹甲" required />
      </label>
      <label class="apply-roster">
        <span>已确认可到场成员（留空取活动登记的传承人）</span>
        <input v-model="form.上台传承人" data-testid="apply-performers" placeholder="多名成员用顿号分隔" />
      </label>
      <div class="apply-actions">
        <button class="btn primary" data-testid="submit-application" type="submit" :disabled="submitting">
          {{ submitting ? '提交中…' : '提交拼场申请' }}
        </button>
      </div>
    </form>

    <h4 class="panel-subtitle">③ 排期单与申请结果</h4>
    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr>
            <th>排期单号</th>
            <th>舞台 / 档期</th>
            <th>状态</th>
            <th>申请明细与冲突</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="sheet in sheets" :key="String(sheet.id)" :data-testid="`sheet-${sheet.id}`">
            <td>{{ sheet.排期单号 }}</td>
            <td>
              <strong>{{ sheet.舞台 }}</strong><br />
              <span class="page-desc">{{ sheet.开始时刻 }} 至 {{ sheet.结束时刻 }}</span>
              <div v-if="sheet.关联节庆" class="page-desc">节庆：{{ sheet.关联节庆 }}</div>
            </td>
            <td><span class="badge" :class="statusClass(sheet.status)">{{ sheet.status }}</span></td>
            <td>
              <div v-for="app in sheet.申请列表 || []" :key="app.id" class="application-card" :data-testid="`app-${sheet.id}-${app.id}`">
                <div class="application-head">
                  <strong>{{ app.exhibition_name || `申请${app.id}` }}</strong>
                  <span class="badge" :class="appStatusClass(app.status)">{{ app.status }}</span>
                </div>
                <div class="page-desc">统筹：{{ app.applicant || '—' }}｜成员：{{ app.performers.join('、') || '—' }}</div>
                <ul v-if="app.problems.length" class="problem-list">
                  <li v-for="(problem, i) in app.problems" :key="i" class="error-text">{{ problem }}</li>
                </ul>
                <div v-if="app.status === '已排上'" class="ok-text">
                  已锁定：{{ sheet.开始时刻 }} 至 {{ sheet.结束时刻 }}，可凭单安排原班进场
                </div>
                <div v-else-if="app.status === '未排上'" class="page-desc">
                  未排上本档期，活动保留草稿，可另选档期重新申请
                </div>
              </div>
            </td>
            <td class="sheet-actions">
              <button
                v-if="canAccept(sheet)"
                class="link"
                type="button"
                :data-testid="`accept-${sheet.id}`"
                @click="accept(sheet.id)"
              >受理申请</button>
              <button
                v-if="canLock(sheet)"
                class="link"
                type="button"
                :data-testid="`lock-${sheet.id}`"
                @click="lock(sheet.id)"
              >锁定档期</button>
              <button
                v-if="sheet.status !== '已锁定' && sheet.status !== '已撤回'"
                class="link danger"
                type="button"
                :data-testid="`withdraw-${sheet.id}`"
                @click="withdraw(sheet.id)"
              >撤回</button>
              <span v-if="sheet.status === '已锁定'" class="page-desc">中标：{{ sheet.中标活动 }}</span>
            </td>
          </tr>
          <tr v-if="!sheets.length">
            <td colspan="5" class="empty-state">暂无排期单，提交第一份拼场申请后自动生成。</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import {
  fetchFestivalSlots,
  fetchScheduleSheets,
  runSheetAction,
  submitScheduleApplication,
} from '@/api/scheduling'
import { listEntries } from '@/api/backend-service'
import type { EntryRow, FestivalSlot, ScheduleSheet } from '@/data/types'

const slots = ref<FestivalSlot[]>([])
const sheets = ref<ScheduleSheet[]>([])
const exhibitions = ref<EntryRow[]>([])
const loadingSlots = ref(false)
const submitting = ref(false)
const errorMessage = ref('')

const emptyForm = () => ({
  舞台: '',
  开始时刻: '',
  结束时刻: '',
  展演活动ID: '',
  申请统筹: '',
  上台传承人: '',
})
const form = reactive(emptyForm())

function canAccept(sheet: ScheduleSheet): boolean {
  return sheet.status !== '已锁定'
    && sheet.status !== '已撤回'
    && (sheet.申请列表 || []).some((app) => app.status === '待受理')
}

function canLock(sheet: ScheduleSheet): boolean {
  return sheet.status !== '已锁定'
    && sheet.status !== '已撤回'
    && (sheet.申请列表 || []).some((app) => app.status === '已受理' && app.eligible)
}

function statusClass(status: string): string {
  if (status === '已锁定') return 'badge-locked'
  if (status === '已撤回') return 'badge-withdrawn'
  return 'badge-open'
}

function appStatusClass(status: string): string {
  if (status === '已排上') return 'badge-winner'
  if (status === '资格不符' || status === '未排上') return 'badge-loser'
  return 'badge-open'
}

async function reload() {
  errorMessage.value = ''
  try {
    loadingSlots.value = true
    const [slotData, sheetData, exhibitionData] = await Promise.all([
      fetchFestivalSlots(),
      fetchScheduleSheets(),
      listEntries('exhibition'),
    ])
    slots.value = slotData
    sheets.value = sheetData
    exhibitions.value = exhibitionData.items
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '排期数据读取失败'
  } finally {
    loadingSlots.value = false
  }
}

async function submitApplication() {
  submitting.value = true
  errorMessage.value = ''
  try {
    const values: Record<string, string | number> = { ...form }
    if (!form.上台传承人) delete values.上台传承人
    const result = await submitScheduleApplication(values)
    if (!result.ok) throw new Error(result.message)
    Object.assign(form, emptyForm())
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '拼场申请提交失败'
  } finally {
    submitting.value = false
  }
}

async function runSheet(action: string, sheetId: number) {
  errorMessage.value = ''
  try {
    const result = await runSheetAction(sheetId, action)
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '排期操作失败'
  }
}

const accept = (sheetId: number) => runSheet('受理申请', sheetId)
const lock = (sheetId: number) => runSheet('锁定档期', sheetId)
const withdraw = (sheetId: number) => runSheet('撤回记录', sheetId)

onMounted(reload)
</script>

<style scoped>
.scheduling-panel {
  margin-top: 28px;
  padding: 18px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
}
.panel-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.panel-subtitle { margin: 18px 0 8px; font-size: 15px; }
.apply-form {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px 14px;
  padding: 14px;
  background: #f6f8f5;
  border: 1px solid var(--border);
  border-radius: 10px;
}
.apply-form label span { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
.apply-form input,
.apply-form select { width: 100%; padding: 8px; border: 1px solid #9eafa4; border-radius: 6px; font: inherit; }
.apply-roster { grid-column: 1 / -1; }
.apply-actions { grid-column: 1 / -1; display: flex; justify-content: flex-end; }
.application-card {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px 10px;
  margin-bottom: 8px;
  background: #fbfdfb;
}
.application-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.problem-list { margin: 6px 0 0; padding-left: 16px; }
.sheet-actions { display: flex; flex-direction: column; gap: 6px; align-items: flex-start; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; white-space: nowrap; }
.badge-open { background: #e6ede7; color: #344e40; }
.badge-locked { background: #f4e4d4; color: #8a4b12; }
.badge-withdrawn { background: #e7e7e7; color: #666; }
.badge-winner { background: #dce9cc; color: #2c5530; }
.badge-loser { background: #f7d9d4; color: #9b2c20; }
.ok-text { color: #2c5530; font-size: 12px; margin-top: 4px; }
.link.danger { color: #9b2c20; }
</style>
