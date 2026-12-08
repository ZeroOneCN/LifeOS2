import { Fragment, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Pencil,
  Plus,
  Trash2,
} from 'lucide-react'

import { PageHeader } from '@/components/page-header'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { useConfirm } from '@/components/ui/confirm-dialog'
import { DatePicker } from '@/components/ui/date-picker'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { MonthPicker } from '@/components/ui/month-picker'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import { Tip } from '@/components/ui/tip'
import { useRealtime } from '@/hooks/use-realtime'
import { api } from '@/lib/api'
import { toast } from 'sonner'

import { fmt, remainingOf, round2 } from './shared'

/* ---------------- 跨月账单总览 ---------------- */

type LoanPlatform = {
  id: number
  name: string
  bill_day?: number
  due_day?: number
  grace_days?: number
  grace_auto?: boolean
  grace_hour?: number
}
type LoanBill = {
  id: number
  platform_id?: number
  bill_month: string
  due_date?: string
  amount: number
  interest?: number
  paid_amount: number
  status: 'pending' | 'partial' | 'cleared'
  grace_applied?: boolean
  note?: string
}

const billStatusMeta: Record<string, { label: string; className: string }> = {
  pending: { label: '待还', className: 'bg-warning-muted text-warning-muted-foreground' },
  partial: { label: '部分已还', className: 'bg-info-muted text-info-muted-foreground' },
  cleared: { label: '已结清', className: 'bg-success-muted text-success-muted-foreground' },
}

/** 补零到两位，用于拼接 YYYY-MM。 */
const pad2 = (n: number) => String(n).padStart(2, '0')

/** 当前年月（YYYY-MM）。 */
const currentYm = () => {
  const n = new Date()
  return `${n.getFullYear()}-${pad2(n.getMonth() + 1)}`
}

/**
 * 网贷账单总览页：按年份平铺 12 个月的账单，支持跨年月快速跳转与单条增删改。
 * 相比「账单管理」里逐月翻页，这里一次性拉取全部账单，分期后可直接跳到未来月份补录。
 * @returns 账单总览页面
 */
export function LoanLedgerPage() {
  const navigate = useNavigate()
  const realtimeTick = useRealtime(30_000)
  const [platforms, setPlatforms] = useState<LoanPlatform[]>([])
  const [bills, setBills] = useState<LoanBill[]>([])
  const [loaded, setLoaded] = useState(false)
  const [year, setYear] = useState(() => new Date().getFullYear())
  const [platformId, setPlatformId] = useState('all')
  // 月份跳转的目标月与滚动信号：anchor 保持目标月，tick 让重复选择同一月也能再次滚动
  const [jumpValue, setJumpValue] = useState(currentYm)
  const [anchor, setAnchor] = useState<string | null>(null)
  const [jumpTick, setJumpTick] = useState(0)
  const [dialog, setDialog] = useState<null | { editing?: LoanBill }>(null)
  const [form, setForm] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  const { confirm, dialog: confirmDialog } = useConfirm({
    title: '确认删除',
    description: '确定删除这条账单吗？此操作不可恢复。',
  })

  /** 拉取全部借款平台与账单（账单可能超过单页上限，循环取全量）。 */
  const loadAll = async () => {
    const pf = await api.list<LoanPlatform>('/finance/loan-platforms', { page_size: 100 })
    setPlatforms(pf.items)

    const all: LoanBill[] = []
    let page = 1
    let total = 0
    do {
      const res = await api.list<LoanBill>('/finance/loan-bills', { page, page_size: 100 })
      all.push(...res.items)
      total = res.total
      page += 1
    } while (all.length < total)
    setBills(all)
    setLoaded(true)
  }

  useEffect(() => {
    void loadAll()
  }, [realtimeTick])

  /** 平台名称查询，未关联平台时显示占位符。 */
  const platformOf = (id?: number) => platforms.find((p) => p.id === id)
  const platformName = (id?: number) => platformOf(id)?.name ?? '—'

  /**
   * 计算账单的最迟还款日：以账单月为基准取平台还款日，
   * 还款日早于账单日时顺延到次月，日号超出月末时取月末。
   * @param platformKey 平台 ID（字符串）
   * @param billMonth 账单月份（YYYY-MM 或 YYYY-MM-DD）
   * @returns 到期日（YYYY-MM-DD），无法计算时返回空串
   */
  const dueFor = (platformKey: string, billMonth: string) => {
    const pf = platforms.find((p) => p.id === Number(platformKey))
    const day = pf?.due_day
    if (!day || !billMonth) return ''
    const [y, m] = billMonth.split('-').map(Number)
    if (!y || !m) return ''
    const crossMonth = pf?.bill_day != null && day < pf.bill_day
    const target = new Date(y, m - 1 + (crossMonth ? 1 : 0), 1)
    const ty = target.getFullYear()
    const tm = target.getMonth() + 1
    const last = new Date(ty, tm, 0).getDate()
    const dd = Math.min(day, last)
    return `${ty}-${pad2(tm)}-${pad2(dd)}`
  }

  /**
   * 容时最终截止时间文案（如「2026-11-01 17:00」），截止为当天结束时只显示日期。
   * @param platformId 平台 ID
   * @param due 原还款日
   * @returns 最终截止时间文案
   */
  const graceDeadlineText = (platformId?: number, due?: string) => {
    const pf = platformOf(platformId)
    if (!pf || !(pf.grace_days ?? 0) || !due) return ''
    const d = new Date(`${due}T00:00:00`)
    d.setDate(d.getDate() + (pf.grace_days ?? 0))
    const hour = pf.grace_hour ?? 0
    const day = `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`
    return hour > 0 ? `${day} ${pad2(hour)}:00` : day
  }

  // 平台筛选后的账单
  const filteredBills = useMemo(
    () =>
      platformId === 'all'
        ? bills
        : bills.filter((b) => String(b.platform_id ?? '') === platformId),
    [bills, platformId],
  )
  // 当前年份的账单
  const yearBills = useMemo(
    () => filteredBills.filter((b) => b.bill_month.slice(0, 4) === String(year)),
    [filteredBills, year],
  )
  /**
   * 当前年份按 12 个月分组（倒序：12 月在上），
   * 即使某月没有账单也保留分组，保证月份跳转始终有落点并可直接补录。
   */
  const groups = useMemo(
    () =>
      Array.from({ length: 12 }, (_, i) => {
        const month = 12 - i
        const ym = `${year}-${pad2(month)}`
        const items = yearBills
          .filter((b) => b.bill_month.slice(0, 7) === ym)
          .sort(
            (a, b) =>
              platformName(a.platform_id).localeCompare(platformName(b.platform_id), 'zh') ||
              a.id - b.id,
          )
        return { ym, month, items }
      }),
    // platformName 依赖 platforms，这里显式声明
    [yearBills, year, platforms],
  )
  // 年度合计：应还 / 已还 / 剩余
  const summary = useMemo(
    () =>
      yearBills.reduce(
        (acc, b) => ({
          count: acc.count + 1,
          amount: round2(acc.amount + b.amount),
          paid: round2(acc.paid + b.paid_amount),
          remaining: round2(acc.remaining + remainingOf(b.amount, b.paid_amount)),
        }),
        { count: 0, amount: 0, paid: 0, remaining: 0 },
      ),
    [yearBills],
  )
  // 年份下拉候选：覆盖账单年份、当前年份与正在查看的年份
  const years = useMemo(() => {
    const set = new Set<number>([new Date().getFullYear(), year])
    bills.forEach((b) => set.add(Number(b.bill_month.slice(0, 4))))
    const list = Array.from(set).filter((y) => !Number.isNaN(y))
    const min = Math.min(...list)
    const max = Math.max(...list)
    return Array.from({ length: max - min + 1 }, (_, i) => min + i)
  }, [bills, year])

  /** 切换年份：重置滚动目标，月份选择器回到该年当前月。 */
  const goYear = (y: number) => {
    setYear(y)
    setAnchor(null)
    setJumpValue(`${y}-${pad2(new Date().getMonth() + 1)}`)
  }

  /** 跳转到指定年月并滚动到对应分组（跨年也能一步到位）。 */
  const jumpTo = (ym: string) => {
    const [y] = ym.split('-')
    setYear(Number(y))
    setJumpValue(ym)
    setAnchor(ym)
    setJumpTick((t) => t + 1)
  }

  useEffect(() => {
    if (!anchor) return
    const el = document.getElementById(`ledger-month-${anchor}`)
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [anchor, jumpTick, year])

  /**
   * 打开新增账单弹窗。
   * @param month 预填的账单月（YYYY-MM），缺省用当前跳转目标月
   */
  const openCreate = (month?: string) => {
    if (platforms.length === 0) {
      toast.error('请先在「账单管理」中添加借款平台')
      return
    }
    const pfId = String(platforms[0].id)
    const bm = month ?? jumpValue
    setForm({
      platform_id: pfId,
      bill_month: `${bm}-01`,
      due_date: dueFor(pfId, bm),
      amount: '',
      interest: '0',
      paid_amount: '0',
      status: 'pending',
      grace_applied: '0',
      note: '',
    })
    setDialog({})
  }

  /** 打开编辑账单弹窗，按现有字段回填表单。 */
  const openEdit = (b: LoanBill) => {
    setForm({
      platform_id: b.platform_id ? String(b.platform_id) : '',
      bill_month: b.bill_month,
      due_date: b.due_date ?? '',
      amount: String(b.amount),
      interest: String(b.interest ?? 0),
      paid_amount: String(b.paid_amount),
      status: b.status,
      grace_applied: b.grace_applied ? '1' : '0',
      note: b.note ?? '',
    })
    setDialog({ editing: b })
  }

  /** 保存账单（新增或更新），成功后跳到对应年月并刷新数据。 */
  const saveBill = async () => {
    if (!form.platform_id) {
      toast.error('请选择借款平台')
      return
    }
    if (!form.bill_month) {
      toast.error('请选择账单月份')
      return
    }
    if (!form.amount || Number.isNaN(Number(form.amount))) {
      toast.error('请填写应付欠款')
      return
    }
    // 账单月统一落库为 YYYY-MM-01
    const billMonth = /^\d{4}-\d{2}$/.test(form.bill_month)
      ? `${form.bill_month}-01`
      : form.bill_month
    const payload = {
      platform_id: Number(form.platform_id),
      bill_month: billMonth,
      due_date: form.due_date || null,
      amount: Number(form.amount),
      interest: form.interest ? Number(form.interest) : 0,
      paid_amount: Number(form.paid_amount || 0),
      status: form.status,
      grace_applied: form.grace_applied === '1',
      note: form.note || null,
    }
    setSaving(true)
    try {
      if (dialog?.editing) {
        await api.update('/finance/loan-bills', dialog.editing.id, payload)
        toast.success('账单已更新')
      } else {
        await api.create('/finance/loan-bills', payload)
        toast.success('账单已新增')
      }
      setDialog(null)
      await loadAll()
      jumpTo(billMonth.slice(0, 7))
    } catch (e) {
      toast.error('保存失败', { description: (e as Error).message })
    } finally {
      setSaving(false)
    }
  }

  /** 删除账单，二次确认后刷新数据。 */
  const removeBill = async (b: LoanBill) => {
    if (!(await confirm())) return
    try {
      await api.remove('/finance/loan-bills', b.id)
      await loadAll()
      toast.success('账单已删除')
    } catch (e) {
      toast.error('删除失败', {
        description: e instanceof Error ? e.message : '请稍后重试',
      })
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        title="网贷账单总览"
        description="按年平铺全部网贷账单，跨年月一键跳转，直接新增、编辑、删除。"
        actions={
          <Button variant="outline" onClick={() => navigate('/finance/bills')}>
            <ArrowLeft /> 返回账单管理
          </Button>
        }
      />

      {/* 工具条：年份 / 月份跳转 / 平台筛选 / 新增 */}
      <Card>
        <CardContent className="flex flex-col gap-3 p-4">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
            <div className="flex items-center gap-1">
              <Button variant="outline" size="icon" aria-label="上一年" onClick={() => goYear(year - 1)}>
                <ChevronLeft />
              </Button>
              <Select value={String(year)} onValueChange={(v) => goYear(Number(v))}>
                <SelectTrigger className="w-28">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {years.map((y) => (
                    <SelectItem key={y} value={String(y)}>
                      {y} 年
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button variant="outline" size="icon" aria-label="下一年" onClick={() => goYear(year + 1)}>
                <ChevronRight />
              </Button>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-sm text-muted-foreground">跳转月份</span>
              <MonthPicker
                value={`${jumpValue}-01`}
                onChange={(v) => jumpTo(v.slice(0, 7))}
                className="w-[140px]"
              />
              <Button variant="outline" size="sm" onClick={() => jumpTo(currentYm())}>
                回到当月
              </Button>
            </div>

            <Select value={platformId} onValueChange={setPlatformId}>
              <SelectTrigger className="w-40">
                <SelectValue placeholder="全部平台" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">全部平台</SelectItem>
                {platforms.map((p) => (
                  <SelectItem key={p.id} value={String(p.id)}>
                    {p.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Button className="ml-auto" onClick={() => openCreate()}>
              <Plus /> 新增账单
            </Button>
          </div>

          {/* 年度合计 */}
          <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-sm">
            <span className="font-medium">{year} 年合计</span>
            <span className="text-muted-foreground">
              账单 <span className="font-medium text-foreground tabular-nums">{summary.count}</span> 笔
            </span>
            <span className="text-muted-foreground">
              应还 <span className="font-medium text-foreground tabular-nums">{fmt(summary.amount)}</span>
            </span>
            <span className="text-muted-foreground">
              已还 <span className="font-medium text-foreground tabular-nums">{fmt(summary.paid)}</span>
            </span>
            <span className="text-muted-foreground">
              剩余{' '}
              <span className={`font-medium tabular-nums ${summary.remaining > 0 ? 'text-danger' : 'text-success'}`}>
                {fmt(summary.remaining)}
              </span>
            </span>
          </div>
        </CardContent>
      </Card>

      {/* 账单列表：按 12 个月分组，空月份保留占位与补录入口 */}
      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-[160px]">平台</TableHead>
                <TableHead>还款日</TableHead>
                <TableHead className="whitespace-nowrap">
                  欠款 <span className="mx-1 text-muted-foreground/40">|</span> 利息
                </TableHead>
                <TableHead className="whitespace-nowrap">
                  已还 <span className="mx-1 text-muted-foreground/40">|</span> 剩余
                </TableHead>
                <TableHead>状态</TableHead>
                <TableHead>容时</TableHead>
                <TableHead className="w-24">操作</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {!loaded ? (
                Array.from({ length: 8 }).map((_, i) => (
                  <TableRow key={`ledger-skeleton-${i}`}>
                    <TableCell colSpan={7} className="h-[49px]">
                      <Skeleton className="h-4 w-2/3" />
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                groups.map((g) => {
                  const groupSummary = g.items.reduce(
                    (acc, b) => ({
                      amount: acc.amount + b.amount,
                      paid: acc.paid + b.paid_amount,
                      remaining: acc.remaining + remainingOf(b.amount, b.paid_amount),
                    }),
                    { amount: 0, paid: 0, remaining: 0 },
                  )
                  return (
                    <Fragment key={g.ym}>
                      {/* 月份分组头：合计 + 该月新增入口 */}
                      <TableRow
                        id={`ledger-month-${g.ym}`}
                        className={anchor === g.ym ? 'bg-primary/5' : 'bg-muted/40'}
                      >
                        <TableCell colSpan={7} className="py-2">
                          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                            <span className="text-sm font-semibold">
                              {year} 年 {g.month} 月
                            </span>
                            <span className="text-xs text-muted-foreground">
                              {g.items.length} 笔
                            </span>
                            {g.items.length > 0 && (
                              <span className="text-xs text-muted-foreground">
                                应还 {fmt(groupSummary.amount)} · 已还 {fmt(groupSummary.paid)} · 剩余{' '}
                                <span className={groupSummary.remaining > 0 ? 'text-danger' : 'text-success'}>
                                  {fmt(groupSummary.remaining)}
                                </span>
                              </span>
                            )}
                            <Button
                              size="sm"
                              variant="ghost"
                              className="ml-auto h-7"
                              onClick={() => openCreate(g.ym)}
                            >
                              <Plus className="size-3.5" /> 新增该月账单
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>

                      {g.items.length === 0 ? (
                        <TableRow>
                          <TableCell colSpan={7} className="py-3 text-center text-xs text-muted-foreground">
                            本月暂无账单
                          </TableCell>
                        </TableRow>
                      ) : (
                        g.items.map((b) => {
                          const remaining = remainingOf(b.amount, b.paid_amount)
                          const interest = b.interest ?? 0
                          const pf = platformOf(b.platform_id)
                          const graceOn =
                            (pf?.grace_days ?? 0) > 0 && (!!pf?.grace_auto || !!b.grace_applied)
                          return (
                            <TableRow key={b.id}>
                              <TableCell className="font-medium">{platformName(b.platform_id)}</TableCell>
                              <TableCell className="whitespace-nowrap text-muted-foreground">
                                {b.due_date ?? '—'}
                              </TableCell>
                              <TableCell className="whitespace-nowrap tabular-nums">
                                <span className="font-medium">{fmt(b.amount)}</span>
                                {interest > 0 && (
                                  <>
                                    <span className="mx-1.5 text-muted-foreground/40">|</span>
                                    <span className="text-warning">{fmt(interest)}</span>
                                  </>
                                )}
                              </TableCell>
                              <TableCell className="whitespace-nowrap tabular-nums">
                                <span className="font-medium">{fmt(b.paid_amount)}</span>
                                <span className="mx-1.5 text-muted-foreground/40">|</span>
                                <span className={remaining > 0 ? 'text-danger' : 'text-success'}>
                                  {fmt(remaining)}
                                </span>
                              </TableCell>
                              <TableCell>
                                <Badge className={billStatusMeta[b.status]?.className}>
                                  {billStatusMeta[b.status]?.label ?? b.status}
                                </Badge>
                              </TableCell>
                              <TableCell>
                                {graceOn ? (
                                  <Tip
                                    label={`最终还款日 ${graceDeadlineText(b.platform_id, b.due_date)}`}
                                  >
                                    <Badge
                                      variant="outline"
                                      className="border-decor-indigo/40 text-decor-indigo"
                                    >
                                      {pf?.grace_auto
                                        ? `自动容时 ${pf.grace_days} 天`
                                        : `容时 +${pf?.grace_days ?? 0}`}
                                    </Badge>
                                  </Tip>
                                ) : (
                                  <span className="text-xs text-muted-foreground">—</span>
                                )}
                              </TableCell>
                              <TableCell>
                                <div className="flex items-center gap-1">
                                  <Tip label="编辑">
                                    <Button variant="ghost" size="icon" onClick={() => openEdit(b)}>
                                      <Pencil className="size-3.5" />
                                    </Button>
                                  </Tip>
                                  <Tip label="删除">
                                    <Button
                                      variant="ghost"
                                      size="icon"
                                      className="text-destructive"
                                      onClick={() => removeBill(b)}
                                    >
                                      <Trash2 className="size-3.5" />
                                    </Button>
                                  </Tip>
                                </div>
                              </TableCell>
                            </TableRow>
                          )
                        })
                      )}
                    </Fragment>
                  )
                })
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* 账单新增/编辑弹窗：字段与「账单管理」一致 */}
      <Dialog open={dialog !== null} onOpenChange={(o) => !o && setDialog(null)}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{dialog?.editing ? '编辑账单' : '新增账单'}</DialogTitle>
            <DialogDescription>填写应交欠款总额，若有差异可单列利息用于展示。</DialogDescription>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label>
                平台 <span className="text-destructive">*</span>
              </Label>
              <Select
                value={form.platform_id}
                onValueChange={(v) =>
                  setForm({ ...form, platform_id: v, due_date: dueFor(v, form.bill_month) })
                }
              >
                <SelectTrigger>
                  <SelectValue placeholder="选择平台" />
                </SelectTrigger>
                <SelectContent>
                  {platforms.map((p) => (
                    <SelectItem key={p.id} value={String(p.id)}>
                      {p.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label>
                账单月份 <span className="text-destructive">*</span>
              </Label>
              <MonthPicker
                value={form.bill_month}
                onChange={(v) =>
                  setForm({ ...form, bill_month: v, due_date: dueFor(form.platform_id, v) })
                }
              />
            </div>
            <div className="space-y-2">
              <Label>
                到期日 <span className="text-muted-foreground">(按平台还款日自动算)</span>
              </Label>
              <DatePicker
                value={form.due_date}
                onChange={(v) => setForm({ ...form, due_date: v })}
              />
            </div>
            <div className="space-y-2">
              <Label>
                应付欠款(含利息) <span className="text-destructive">*</span>
              </Label>
              <Input
                type="number"
                min={0}
                step="0.01"
                value={form.amount ?? ''}
                onChange={(e) => setForm({ ...form, amount: e.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label>其中利息</Label>
              <Input
                type="number"
                min={0}
                step="0.01"
                value={form.interest ?? '0'}
                onChange={(e) => setForm({ ...form, interest: e.target.value })}
                placeholder="无则为 0"
              />
            </div>
            <div className="space-y-2">
              <Label>状态</Label>
              <Select
                value={form.status ?? 'pending'}
                onValueChange={(v) => setForm({ ...form, status: v })}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="pending">待还</SelectItem>
                  <SelectItem value="partial">部分已还</SelectItem>
                  <SelectItem value="cleared">已结清</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="col-span-2 flex items-center justify-between rounded-md border px-3 py-2">
              <Label htmlFor="ledger-grace-applied" className="cursor-pointer">
                已申请容时服务
              </Label>
              <Switch
                id="ledger-grace-applied"
                checked={form.grace_applied === '1'}
                onCheckedChange={(v) => setForm({ ...form, grace_applied: v ? '1' : '0' })}
              />
            </div>
            <div className="col-span-2 space-y-2">
              <Label>备注</Label>
              <Textarea
                value={form.note ?? ''}
                onChange={(e) => setForm({ ...form, note: e.target.value })}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialog(null)}>
              取消
            </Button>
            <Button onClick={saveBill} disabled={saving}>
              {saving && <Loader2 className="animate-spin" />}保存
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {confirmDialog}
    </div>
  )
}
