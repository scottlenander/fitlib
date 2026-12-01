// Goals in words, and targets as typed turned into what's stored.
import type { Goal, GoalMeasure, GoalPeriod } from '../api/goals'
import * as f from '../shared/format'

export const PERIODS: { id: GoalPeriod; label: string }[] = [
  { id: 'week', label: 'Each week' },
  { id: 'month', label: 'Each month' },
]

export const MEASURES: { id: GoalMeasure; label: string }[] = [
  { id: 'time', label: 'Riding time' },
  { id: 'distance', label: 'Distance' },
  { id: 'climbing', label: 'Climbing' },
  { id: 'tss', label: 'TSS' },
  { id: 'rides', label: 'Rides' },
]

const NAMES: Record<GoalMeasure, string> = {
  time: 'riding time',
  distance: 'distance',
  climbing: 'climbing',
  tss: 'TSS',
  rides: 'rides',
}

// "weekly riding time", "monthly TSS", for the middle of a sentence.
export function goalPhrase(goal: Pick<Goal, 'period' | 'measure'>): string {
  return `${goal.period === 'week' ? 'weekly' : 'monthly'} ${NAMES[goal.measure]}`
}

// "Weekly riding time", "Monthly distance".
export function goalName(goal: Pick<Goal, 'period' | 'measure'>): string {
  const phrase = goalPhrase(goal)
  return phrase[0]!.toUpperCase() + phrase.slice(1)
}

// "8 h", "45 min", "5 h 20 min".
function hours(seconds: number): string {
  const total = Math.round(seconds / 60)
  const h = Math.floor(total / 60)
  const m = total % 60
  if (!h) return `${m} min`
  return m ? `${h} h ${m} min` : `${h} h`
}

// An amount in the goal's unit: "5 h 20 min", "93.2 mi", "3,000 ft", "450 TSS", "3 rides".
export function goalAmount(measure: GoalMeasure, value: number, units: f.Units): string {
  switch (measure) {
    case 'time':
      return hours(value)
    case 'distance':
      return f.distance(value, units)
    case 'climbing':
      return f.elevation(value, units)
    case 'tss':
      return `${Math.round(value)} TSS`
    case 'rides':
      return `${value} ${value === 1 ? 'ride' : 'rides'}`
  }
}

// "5 h 20 min of 8 h this week", "2 of 12 rides this month".
export function progressText(goal: Goal, units: f.Units): string {
  const target = goalAmount(goal.measure, goal.target, units)
  const amount =
    goal.measure === 'rides' || goal.measure === 'tss'
      ? String(Math.round(goal.amount))
      : goalAmount(goal.measure, goal.amount, units)
  return `${amount} of ${target} this ${goal.period}`
}

// "Met 3 weeks in a row. Met 9 of the last 12 weeks." Empty for a goal with no record yet.
export function recordText(goal: Goal): string {
  const word = (n: number) => `${goal.period}${n === 1 ? '' : 's'}`
  const parts = []
  if (goal.streak > 0) parts.push(`Met ${goal.streak} ${word(goal.streak)} in a row.`)
  const n = goal.history.length
  if (n > 0) {
    const met = goal.history.filter((r) => r.met).length
    parts.push(
      n === 1
        ? `${met ? 'Met' : 'Missed'} last ${goal.period}.`
        : `Met ${met} of the last ${n} ${word(n)}.`,
    )
  }
  return parts.join(' ')
}

// The unit a target is typed in.
export function targetUnit(measure: GoalMeasure, units: f.Units): string {
  if (measure === 'time') return 'hours'
  if (measure === 'distance') return f.distanceUnit(units)
  if (measure === 'climbing') return f.elevationUnit(units)
  return measure === 'tss' ? 'TSS' : 'rides'
}

// A target as typed (hours, mi or km, ft or m, TSS, rides) in what's stored (seconds,
// metres, TSS, rides), or why it can't be.
export function targetValue(
  measure: GoalMeasure,
  text: string,
  units: f.Units,
): { target: number } | { error: string } {
  const value = Number(text.trim())
  if (text.trim() === '' || !Number.isFinite(value) || value <= 0)
    return { error: 'Give a target above 0.' }
  if (measure === 'rides' && !Number.isInteger(value))
    return { error: 'Give a whole number of rides.' }
  switch (measure) {
    case 'time':
      return { target: Math.round(value * 3600) }
    case 'distance':
      return { target: f.metresFromDistance(value, units) }
    case 'climbing':
      return { target: f.metresFromElevation(value, units) }
    default:
      return { target: value }
  }
}
