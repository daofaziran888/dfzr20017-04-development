/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
  /** 登记弹窗里真正可填的字段；缺省时取 fields。排期单等只读模块用它收窄表单。 */
  createFields?: string[]
}

export type FestivalSlot = {
  festival_id: number
  festival_name: string
  stage: string
  start: string
  end: string
  raw: string
  locked: boolean
  occupied_by: {
    sheet_id: number
    sheet_no: string
    exhibition_id: number | null
    exhibition_name: string
    slot: string
  }[]
}

export type ScheduleApplication = {
  id: number
  applicant: string
  exhibition_id: number | null
  exhibition_name: string
  performers: string[]
  status: string
  eligible: boolean
  problems: string[]
  stage_conflicts: { message: string; [key: string]: unknown }[]
  performer_conflicts: { message: string; [key: string]: unknown }[]
  remark: string
}

export type ScheduleSheet = EntryRow & {
  排期单号: string
  舞台: string
  开始时刻: string
  结束时刻: string
  关联节庆: string
  中标活动: string
  申请列表?: ScheduleApplication[]
  中标申请?: {
    application_id: number
    applicant: string
    exhibition_id: number | null
    exhibition_name: string
    performers: string[]
    slot: string
  } | null
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}
