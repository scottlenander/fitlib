// The trends page's summary: where fitness, fatigue, form and FTP stand at the end of a range,
// and how the last week's TSS compares with the weeks before. Each card's ⓘ popover says how to
// read it.
import type { FitnessDay, Ftp } from '../api/trends'
import { banded, bandIndex, type Band, type FigureGuide } from '../shared/figureGuide'
import type { Stat } from '../shared/Stats'
import * as f from '../shared/format'
import { addDays } from './trendsQuery'

// A whole number with its sign: form above zero is fresh, below is tired.
export const signed = (value: number) => `${value > 0.5 ? '+' : ''}${value.toFixed(0)}`

export const FITNESS_BANDS: Band[] = [
  { below: 30, range: 'Under 30', meaning: 'Casual riding' },
  { below: 60, range: '30 to 60', meaning: 'Riding regularly' },
  { below: 90, range: '60 to 90', meaning: 'Well trained' },
  { below: null, range: '90 and up', meaning: 'Heavy training' },
]

// Fatigue against fitness (fatigue − fitness).
export const FATIGUE_BANDS: Band[] = [
  { below: -5, range: 'Well below fitness', meaning: 'Recovering or tapering' },
  { below: 5, range: 'Close to fitness', meaning: 'Holding steady' },
  { below: null, range: 'Above fitness', meaning: 'Building, and carrying fatigue' },
]

// Form (TSB), with a short name for the card's note.
export const FORM_BANDS: (Band & { name: string })[] = [
  { below: -30, range: 'Below −30', meaning: 'Overreaching: rest soon', name: 'overreaching' },
  { below: -10, range: '−30 to −10', meaning: 'Productive training', name: 'training' },
  { below: 5, range: '−10 to +5', meaning: 'Neutral: maintaining', name: 'neutral' },
  { below: 25, range: '+5 to +25', meaning: 'Fresh: ready to race', name: 'fresh' },
  {
    below: null,
    range: '+25 and up',
    meaning: 'Very fresh: fitness fades if it stays here',
    name: 'very fresh',
  },
]

// The name of the band a form value is in ("fresh"), or null without one.
export function formBand(form: number | null | undefined): string | null {
  const index = bandIndex(FORM_BANDS, form === null || form === undefined ? form : Math.round(form))
  return index === null ? null : FORM_BANDS[index]!.name
}

// The 7-day blocks compared, newest last, and how the last compares with the ones before.
export type WeeklyTss = {
  blocks: { since: string; until: string; tss: number }[]
  last: number
  // The average of the earlier blocks, or null with none.
  average: number | null
  // The change from that average, in percent, or null without one to compare with.
  change: number | null
  direction: 'up' | 'down' | 'steady' | null
}

// Within this many percent of the average counts as steady.
export const STEADY_PCT = 10
const WEEKS_BACK = 4

// The last 7 days' TSS up to `until`, against the average of up to 4 blocks of 7 days before.
// Blocks starting before the first day given (the first ride, or the days asked for) are left
// out rather than counted as zero.
export function weeklyTss(days: FitnessDay[], until: string): WeeklyTss {
  const tss = new Map(days.map((d) => [d.day, d.tss]))
  const first = days[0]?.day
  const blocks: WeeklyTss['blocks'] = []
  for (let back = WEEKS_BACK; back >= 0; back--) {
    const end = addDays(until, -7 * back)
    const start = addDays(end, -6)
    if (back > 0 && (first === undefined || start < first)) continue
    let sum = 0
    for (let i = 0; i < 7; i++) sum += tss.get(addDays(start, i)) ?? 0
    blocks.push({ since: start, until: end, tss: sum })
  }
  const last = blocks[blocks.length - 1]!.tss
  const earlier = blocks.slice(0, -1)
  const average = earlier.length ? earlier.reduce((s, b) => s + b.tss, 0) / earlier.length : null
  const change = average ? ((last - average) / average) * 100 : null
  const direction =
    change === null ? null : Math.abs(change) <= STEADY_PCT ? 'steady' : change > 0 ? 'up' : 'down'
  return { blocks, last, average, change, direction }
}

// The TSS card's note: "↑ 12 % above 4-week avg (375)".
export function weeklyNote(w: WeeklyTss): string {
  if (w.average === null) return 'no earlier weeks yet'
  const weeks = w.blocks.length - 1
  const avg = `${weeks}-wk avg (${f.tss(w.average)})`
  if (w.change === null) return `${avg}`
  const pct = `${Math.abs(w.change).toFixed(0)} %`
  if (w.direction === 'up') return `↑ ${pct} above ${avg}`
  if (w.direction === 'down') return `↓ ${pct} below ${avg}`
  return `steady: ${avg}`
}

// "179 / 178 W": the set FTP and the estimate, a dash for either missing.
export function ftpPair(point: Ftp['points'][number] | undefined): string {
  if (!point || (point.ftp === null && point.estimated === null)) return f.DASH
  const part = (w: number | null) => (w === null ? f.DASH : w.toFixed(0))
  return `${part(point.ftp)} / ${part(point.estimated)} W`
}

// The figures over the charts: fitness, fatigue and form on the range's last day, the last 7
// days' TSS against the weeks before (from `recent`, the 35 days up to the range's end), and
// the set and estimated FTP at its end. Dashes where there's nothing yet.
export function trendSummary(
  days: FitnessDay[],
  recent: FitnessDay[],
  ftp: Ftp['points'],
  until: string,
): Stat[] {
  const last = days[days.length - 1]
  const weekAgo = recent.find((d) => d.day === addDays(until, -7))
  const lastFtp = ftp[ftp.length - 1]
  const weekly = weeklyTss(recent, until)
  const band = formBand(last?.form)
  return [
    {
      label: 'Fitness',
      value: last ? last.fitness.toFixed(0) : f.DASH,
      note: 'CTL',
      hint: 'Daily TSS averaged over 42 days',
      about: fitnessGuide(last?.fitness, last && weekAgo ? last.fitness - weekAgo.fitness : null),
    },
    {
      label: 'Fatigue',
      value: last ? last.fatigue.toFixed(0) : f.DASH,
      note: 'ATL',
      hint: 'Daily TSS averaged over 7 days',
      about: fatigueGuide(last),
    },
    {
      label: 'Form',
      value: last ? signed(last.form) : f.DASH,
      note: band ? `TSB · ${band}` : 'TSB',
      hint: "Yesterday's fitness minus fatigue",
      about: formGuide(last?.form),
    },
    {
      label: 'TSS, last 7 days',
      value: f.tss(weekly.last),
      note: weeklyNote(weekly),
      hint: 'The last 7 days against the weeks before',
      about: weeklyGuide(weekly),
    },
    {
      label: 'FTP',
      value: ftpPair(lastFtp),
      note: 'set / estimated',
      hint: 'Set by you, and estimated from your rides',
      about: ftpPairGuide(lastFtp),
    },
  ]
}

function fitnessGuide(fitness: number | undefined, ramp: number | null): FigureGuide {
  return {
    title: 'Fitness (CTL, Chronic Training Load)',
    what: 'About the daily TSS your training has built you up to absorb, averaged over 42 days. Higher means fitter, for the kind of riding you’ve been doing.',
    ...banded(FITNESS_BANDS, fitness),
    formula: 'Each day: yesterday’s fitness + (that day’s TSS − yesterday’s fitness) ÷ 42',
    worked:
      ramp === null
        ? undefined
        : `Ramp: ${ramp >= 0 ? '+' : '−'}${Math.abs(ramp).toFixed(1)} in the last 7 days`,
    use: 'Watch the ramp, fitness gained per week: 3 to 7 a week is sustainable; above about 8 risks illness or injury.',
  }
}

function fatigueGuide(day: FitnessDay | undefined): FigureGuide {
  return {
    title: 'Fatigue (ATL, Acute Training Load)',
    what: 'Your recent load: daily TSS averaged over 7 days. Read it against fitness.',
    ...banded(FATIGUE_BANDS, day ? day.fatigue - day.fitness : null),
    formula: 'Each day: yesterday’s fatigue + (that day’s TSS − yesterday’s fatigue) ÷ 7',
    worked: day
      ? `Fatigue ${day.fatigue.toFixed(0)} against fitness ${day.fitness.toFixed(0)}`
      : undefined,
    use: 'Fatigue above fitness builds fitness, but needs recovery days to follow.',
  }
}

function formGuide(form: number | undefined): FigureGuide {
  return {
    title: 'Form (TSB, Training Stress Balance)',
    what: 'How fresh you are: yesterday’s fitness minus fatigue. Below zero you’re carrying fatigue from training; above zero you’re rested.',
    ...banded(FORM_BANDS, form === undefined ? undefined : Math.round(form)),
    formula: 'Yesterday’s fitness − yesterday’s fatigue',
    use: 'Train in the productive range, and plan rest to come up to fresh before an event.',
  }
}

function weeklyGuide(w: WeeklyTss): FigureGuide {
  return {
    title: 'TSS, last 7 days',
    what: 'The TSS of every ride in the last 7 days of the range, against the average of the 4 blocks of 7 days before it. A rolling week, so it reads the same on any day.',
    rowsHeading: 'The last 5 weeks',
    rows: w.blocks.map((b) => ({
      range: `${f.shortDay(b.since)} to ${f.shortDay(b.until)}`,
      meaning: f.tss(b.tss),
    })),
    current: w.blocks.length - 1,
    formula: `(last 7 days − average) ÷ average; steady within ${STEADY_PCT} %`,
    worked:
      w.average === null
        ? undefined
        : `${f.tss(w.last)} against ${f.tss(w.average)}: ${weeklyNote(w)}`,
    use: 'See whether your load is rising or falling. Raise it gradually, with easier weeks between.',
  }
}

function ftpPairGuide(point: Ftp['points'][number] | undefined): FigureGuide {
  return {
    title: 'FTP: set / estimated',
    what: 'The FTP set by you in Settings, and the estimate from your rides, on the range’s last day.',
    formula: 'Estimate: 0.95 × your best 20 minutes in the 6 weeks up to the day',
    worked: point
      ? `${point.ftp === null ? 'No FTP set' : `Set: ${f.watts(point.ftp)}`}; estimated: ${f.watts(point.estimated)}`
      : undefined,
    use: 'When the estimate is well above the set FTP, test and update it in Settings. The estimate lags when you’ve done no hard efforts lately.',
  }
}
