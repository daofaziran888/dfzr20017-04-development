import { request } from './client'
import type { ActionResult, FestivalSlot, ScheduleSheet } from '@/data/types'

/** 从民俗节庆视图取得有效档期（含舞台、时段与已锁定占用）。 */
export async function fetchFestivalSlots(festivalId?: number): Promise<FestivalSlot[]> {
  const query = festivalId ? `?festival_id=${festivalId}` : ''
  const response = await request(`/api/scheduling/festival-slots${query}`)
  if (!response.ok) throw new Error('有效档期读取失败')
  const data = await response.json()
  return data.items as FestivalSlot[]
}

/** 可用拼场排期单：等待结果的统筹在此查明原班能否演出。 */
export async function fetchScheduleSheets(): Promise<ScheduleSheet[]> {
  const response = await request('/api/scheduling/sheets')
  if (!response.ok) throw new Error('拼场排期单读取失败')
  const data = await response.json()
  return data.items as ScheduleSheet[]
}

/** 提交拼场申请；同一舞台同一档期会归集到同一张排期单。 */
export async function submitScheduleApplication(
  values: Record<string, string | number>,
): Promise<ActionResult & { entry?: ScheduleSheet }> {
  const response = await request('/api/scheduling/sheets', {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

/** 排期单动作：受理申请 / 锁定档期 / 撤回记录。 */
export async function runSheetAction(
  sheetId: number,
  action: string,
  applicationId?: number,
): Promise<ActionResult & { entry?: ScheduleSheet }> {
  const response = await request(`/api/scheduling/sheets/${sheetId}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action, application_id: applicationId ?? null }),
  })
  return await response.json()
}
