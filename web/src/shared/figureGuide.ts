// What a figure means and how to read it, shown in the popover on its card. Each guide is built
// from the figure's own numbers, so the formula can be shown worked out and the range the value
// falls in can be marked. The ranges are the usual rough guides (Coggan, Friel), not rules.
import * as f from './format'

// One line of a guide's table: a range and what it means, or a period and its value.
export type GuideRow = { range: string; meaning: string }

export type FigureGuide = {
  // The popover's heading, e.g. "IF (Intensity Factor)".
  title: string
  // What the figure is, in a sentence or two.
  what: string
  // A table: how to read the value, or the numbers behind it.
  rowsHeading?: string
  rows?: GuideRow[]
  // The row this value falls in, marked in the table.
  current?: number | null
  // The formula in words, then with this figure's numbers.
  formula?: string
  worked?: string
  // What to do with it, in a line.
  use?: string
  // Anything else worth knowing, e.g. when the figure can mislead.
  note?: string
}

// A range's upper bound (not included) and what values in it mean; the last has none.
export type Band = { below: number | null; range: string; meaning: string }

// The index of the band a value falls in; a value on a bound goes in the higher band.
export function bandIndex(bands: Band[], value: number | null | undefined): number | null {
  if (value === null || value === undefined || !Number.isFinite(value)) return null
  const index = bands.findIndex((b) => b.below === null || value < b.below)
  return index === -1 ? null : index
}

// The guide's table rows and the marked one, from bands and a value.
export function banded(
  bands: Band[],
  value: number | null | undefined,
): Pick<FigureGuide, 'rows' | 'current'> {
  return {
    rows: bands.map(({ range, meaning }) => ({ range, meaning })),
    current: bandIndex(bands, value),
  }
}

export const IF_BANDS: Band[] = [
  { below: 0.75, range: 'Under 0.75', meaning: 'Recovery or easy endurance' },
  { below: 0.85, range: '0.75 to 0.85', meaning: 'Endurance or tempo' },
  { below: 0.95, range: '0.85 to 0.95', meaning: 'Sweet spot or threshold intervals' },
  { below: 1.05, range: '0.95 to 1.05', meaning: 'A hard hour: a time trial or race' },
  { below: null, range: '1.05 and up', meaning: 'A hard effort shorter than an hour' },
]

export const TSS_BANDS: Band[] = [
  { below: 150, range: 'Under 150', meaning: 'Recovered by the next day' },
  { below: 300, range: '150 to 300', meaning: 'Some fatigue the next day' },
  { below: 450, range: '300 to 450', meaning: 'Tired for about two days' },
  { below: null, range: '450 and up', meaning: 'Tired for several days' },
]

export const TSS_PER_HOUR_BANDS: Band[] = [
  { below: 50, range: 'Under 50', meaning: 'Easy' },
  { below: 70, range: '50 to 70', meaning: 'Endurance' },
  { below: 85, range: '70 to 85', meaning: 'Tempo or sweet spot' },
  { below: 100, range: '85 to 100', meaning: 'Threshold' },
  { below: null, range: '100 and up', meaning: 'Above threshold' },
]

export const VI_BANDS: Band[] = [
  { below: 1.05, range: '1.00 to 1.05', meaning: 'Steady: a trainer, time trial or ERG mode' },
  { below: 1.15, range: '1.05 to 1.15', meaning: 'Rolling roads or a group ride' },
  { below: null, range: '1.15 and up', meaning: 'Surgy: a crit or mountain biking' },
]

export const DECOUPLING_BANDS: Band[] = [
  { below: 0, range: 'Below 0 %', meaning: 'Heart rate fell: usually a warm-up effect' },
  { below: 5, range: '0 to 5 %', meaning: 'Good aerobic endurance at this length and pace' },
  { below: 10, range: '5 to 10 %', meaning: 'Near the limit of your endurance' },
  { below: null, range: '10 % and up', meaning: 'Not yet durable at this length and pace' },
]

// IF: NP against FTP.
export function intensityGuide(np: number | null, ftp: number | null, value: number | null) {
  return {
    title: 'IF (Intensity Factor)',
    what: 'How hard the ride was against your FTP. 1.00 is the pace you could hold for an hour.',
    ...banded(IF_BANDS, value),
    formula: 'NP ÷ FTP',
    worked: worked([f.watts(np), f.watts(ftp)], ' ÷ ', f.ratio(value), np, ftp, value),
    use: 'Check that a ride was as hard, or as easy, as you meant it to be.',
  } satisfies FigureGuide
}

export type TssInputs = {
  tss: number | null
  source: 'power' | 'hr' | null | undefined
  movingS: number
  np: number | null
  ftp: number | null
  intensity: number | null
  thresholdHr: number | null
}

// TSS from power, or from heart rate for rides without power.
export function tssGuide(t: TssInputs): FigureGuide {
  const hours = (t.movingS / 3600).toFixed(2)
  const fromHr = t.source === 'hr'
  return {
    title: 'TSS (Training Stress Score)',
    what: fromHr
      ? 'Training load, from heart rate as the ride has no power. An hour at your threshold heart rate scores 100.'
      : 'Training load: how long and how hard together. An hour at FTP scores 100.',
    ...banded(TSS_BANDS, t.tss),
    formula: fromHr
      ? 'Each riding second adds (heart rate ÷ threshold heart rate)², over 3600, × 100'
      : 'Moving hours × IF² × 100 (seconds × NP × IF ÷ (FTP × 3600) × 100)',
    worked: fromHr
      ? t.tss === null
        ? undefined
        : `Threshold heart rate ${f.bpm(t.thresholdHr)} → ${f.tss(t.tss)}`
      : worked(
          [`${hours} h`, `${f.ratio(t.intensity)}²`, '100'],
          ' × ',
          f.tss(t.tss),
          t.np,
          t.ftp,
          t.tss,
        ),
    use: 'Plan recovery. Each day’s TSS builds fitness and fatigue on the Trends page.',
  }
}

// TSS per hour: how hard, whatever the length.
export function tssPerHourGuide(tss: number | null, movingS: number, value: number | null) {
  return {
    title: 'TSS/hr',
    what: 'TSS for each hour of riding, so rides of any length can be compared for how hard they were.',
    ...banded(TSS_PER_HOUR_BANDS, value),
    formula: 'TSS ÷ moving hours',
    worked: worked(
      [f.tss(tss), `${(movingS / 3600).toFixed(2)} h`],
      ' ÷ ',
      f.tss(value),
      tss,
      value,
    ),
    use: 'Compare how hard rides were, whatever their length. It isn’t added up on Trends.',
    note: 'With TSS from power, it’s 100 × IF². It’s on the same scale for rides scored by heart rate.',
  } satisfies FigureGuide
}

// VI: how even the power was.
export function variabilityGuide(np: number | null, avg: number | null, value: number | null) {
  return {
    title: 'VI (Variability Index)',
    what: 'How even your power was. 1.00 means perfectly steady.',
    ...banded(VI_BANDS, value),
    formula: 'NP ÷ average power',
    worked: worked([f.watts(np), f.watts(avg)], ' ÷ ', f.ratio(value), np, avg, value),
    use: 'Judge pacing. With a high VI, IF and TSS read high against how the ride felt.',
  } satisfies FigureGuide
}

// Decoupling: heart rate drifting up against power.
export function decouplingGuide(value: number | null) {
  return {
    title: 'Decoupling (Pw:HR)',
    what: 'How much your heart rate rose for the same power between the first and second half of the ride.',
    ...banded(DECOUPLING_BANDS, value),
    formula:
      'NP ÷ heart rate for each half; (first half − second half) ÷ first half × 100. ' +
      'Positive: heart rate drifted up.',
    worked: value === null ? undefined : `This ride: ${f.signedPercent(value)}`,
    use: 'Track aerobic endurance: on rides of the same length and pace, it should fall.',
    note: 'Meaningful on steady rides of an hour or more. Intervals, heat and stops distort it.',
  } satisfies FigureGuide
}

// The FTP a ride was measured against: set in Settings, or estimated.
export function ftpGuide(ftp: number | null, estimated: boolean): FigureGuide {
  return {
    title: 'FTP (Functional Threshold Power)',
    what: 'The power you could hold for about an hour. IF, TSS and the power zones are all measured against it.',
    formula: estimated
      ? 'Estimated: 0.95 × your best 20 minutes in the 6 weeks up to the ride'
      : 'Set by you in Settings, for the ride’s date',
    worked:
      ftp === null ? undefined : `This ride: ${f.watts(ftp)}${estimated ? ' (estimated)' : ''}`,
    use: 'Keep it current: set it in Settings after a test. An estimate lags when you’ve done no hard efforts lately.',
  }
}

// "a ÷ b = c", or nothing when any number is missing.
function worked(
  parts: string[],
  op: string,
  result: string,
  ...numbers: (number | null | undefined)[]
): string | undefined {
  if (numbers.some((n) => n === null || n === undefined)) return undefined
  return `${parts.join(op)} = ${result}`
}
