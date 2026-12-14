// The ride page's figures: the summary, in sets that read together, and the training figures.
// Each has a short hint saying what it is.
import type { RideDetail } from '../api/rides'
import type { Stat } from '../shared/Stats'
import * as f from '../shared/format'
import { THRESHOLD_NOTES } from '../shared/tss'
import {
  decouplingGuide,
  ftpGuide,
  intensityGuide,
  tssGuide,
  tssPerHourGuide,
  variabilityGuide,
} from '../shared/figureGuide'

// Three sets: time, distance and climbing; speed, power and work; heart rate and cadence.
// Figures the ride has no data for are left out, and so is a set left empty.
export function rideSummary(ride: RideDetail, units: f.Units): Stat[][] {
  return [
    [
      { label: 'Moving time', value: f.duration(ride.moving_s), hint: 'Time spent riding' },
      { label: 'Elapsed time', value: f.duration(ride.elapsed_s), hint: 'Start to finish' },
      { label: 'Distance', value: f.distance(ride.distance_m, units), hint: 'Distance ridden' },
      { label: 'Climbing', value: f.elevation(ride.ascent_m, units), hint: 'Total ascent' },
    ],
    [
      {
        label: 'Avg speed',
        value: f.speed(ride.avg_speed_mps, units),
        hint: 'Distance over moving time',
      },
      { label: 'Max speed', value: f.speed(ride.max_speed_mps, units), hint: 'Fastest speed' },
      ...(ride.has_power
        ? [
            { label: 'Avg power', value: f.watts(ride.avg_power), hint: 'Average power' },
            { label: 'Max power', value: f.watts(ride.max_power), hint: 'Highest power' },
            { label: 'NP', value: f.watts(ride.np), hint: 'Normalized Power' },
            { label: 'Work', value: f.kilojoules(ride.kj), hint: 'Energy put into the pedals' },
          ]
        : []),
    ],
    [
      ...(ride.has_hr
        ? [
            { label: 'Avg heart rate', value: f.bpm(ride.avg_hr), hint: 'Average heart rate' },
            { label: 'Max heart rate', value: f.bpm(ride.max_hr), hint: 'Highest heart rate' },
          ]
        : []),
      ...(ride.avg_cadence !== null
        ? [{ label: 'Cadence', value: f.rpm(ride.avg_cadence), hint: 'Average cadence' }]
        : []),
    ],
  ].filter((group) => group.length > 0)
}

// FTP-based figures for rides with power; without power, TSS from heart rate and the
// threshold it's measured against. The cards that need it have a guide (the ⓘ popover).
export function rideTraining(ride: RideDetail): Stat[] {
  const t = ride.training
  const tssAbout = tssGuide({
    tss: t.tss,
    source: t.tss_source,
    movingS: ride.moving_s,
    np: ride.np,
    ftp: t.ftp,
    intensity: t.intensity_factor,
    thresholdHr: t.threshold_hr,
  })
  const tssPerHour =
    t.tss_per_hour !== null
      ? [
          {
            label: 'TSS/hr',
            value: f.tss(t.tss_per_hour),
            hint: 'TSS per hour of riding',
            about: tssPerHourGuide(t.tss, ride.moving_s, t.tss_per_hour),
          },
        ]
      : []
  return [
    ...(ride.has_power && t.ftp !== null
      ? [
          {
            label: 'FTP',
            value: f.watts(t.ftp),
            note: t.ftp_estimated ? '(estimated)' : undefined,
            hint: t.ftp_estimated ? '95% of your best 20 min in 6 weeks' : 'Set by you in Settings',
            about: ftpGuide(t.ftp, t.ftp_estimated),
          },
        ]
      : []),
    ...(ride.has_power
      ? [
          {
            label: 'IF',
            value: f.ratio(t.intensity_factor),
            hint: 'NP divided by FTP',
            about: intensityGuide(ride.np, t.ftp, t.intensity_factor),
          },
          {
            label: 'TSS',
            value: f.tss(t.tss),
            hint: 'Training load from power',
            about: tssAbout,
          },
          ...tssPerHour,
          {
            label: 'VI',
            value: f.ratio(ride.vi),
            hint: 'NP divided by avg power',
            about: variabilityGuide(ride.np, ride.avg_power, ride.vi),
          },
        ]
      : []),
    ...(!ride.has_power && t.tss_source === 'hr'
      ? [
          {
            label: 'TSS',
            value: f.tss(t.tss),
            note: '(from heart rate)',
            hint: 'Training load from heart rate',
            about: tssAbout,
          },
          ...tssPerHour,
          {
            label: 'Threshold HR',
            value: f.bpm(t.threshold_hr),
            note: THRESHOLD_NOTES[t.threshold_hr_source ?? 'set'],
            hint: 'Heart rate TSS is measured against',
          },
        ]
      : []),
    ...(t.watts_per_kg !== null
      ? [
          {
            label: 'W/kg',
            value: f.wattsPerKg(t.watts_per_kg),
            hint: 'Avg power divided by weight',
          },
        ]
      : []),
    ...(ride.decoupling_pct !== null
      ? [
          {
            label: 'Decoupling',
            value: f.signedPercent(ride.decoupling_pct),
            hint: 'Heart-rate drift against power',
            about: decouplingGuide(ride.decoupling_pct),
          },
        ]
      : []),
  ]
}
