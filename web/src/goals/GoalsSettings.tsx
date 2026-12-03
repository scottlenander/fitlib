// Goals on Settings: the goals set, with Remove, and a form to set or replace one.
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import {
  useGoals,
  useRemoveGoal,
  useSetGoal,
  type GoalMeasure,
  type GoalPeriod,
} from '../api/goals'
import * as f from '../shared/format'
import { Subsection } from '../shared/Subsection'
import { useUnits } from '../shared/units'
import {
  MEASURES,
  PERIODS,
  goalAmount,
  goalName,
  goalPhrase,
  targetUnit,
  targetValue,
} from './goalText'

// Weekly and monthly targets. Each starts from the week or month it's set in; setting one
// for the same period and measure replaces it.
export function GoalsSettings() {
  const goals = useGoals()
  const remove = useRemoveGoal()
  const { units } = useUnits()
  const items = goals.data?.items ?? []
  return (
    <section aria-labelledby="goals-heading">
      <h2 id="goals-heading">Goals</h2>
      <p className="hint">
        Weekly (from Monday) or monthly targets, tracked on <Link to="/trends">Trends</Link>.
        Setting one again starts it afresh.
      </p>
      {goals.isError && <p role="alert">Couldn't load the goals.</p>}
      {items.length > 0 && (
        <div className="table-scroll">
          <table data-testid="goals-table">
            <caption>Your goals</caption>
            <thead>
              <tr>
                <th scope="col">Goal</th>
                <th scope="col" className="num">
                  Target
                </th>
                <th scope="col">Since</th>
                <th scope="col">
                  <span className="visually-hidden">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((g) => (
                <tr key={`${g.period}-${g.measure}`}>
                  <th scope="row">{goalName(g)}</th>
                  <td className="num">{goalAmount(g.measure, g.target, units)}</td>
                  <td>{f.day(g.since)}</td>
                  <td>
                    <button
                      type="button"
                      aria-label={`Remove the ${goalPhrase(g)} goal`}
                      disabled={remove.isPending}
                      onClick={() => remove.mutate({ period: g.period, measure: g.measure })}
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {remove.isError && <p role="alert">{remove.error.message}</p>}
      <Subsection title="Set a goal">
        <GoalForm />
      </Subsection>
    </section>
  )
}

function GoalForm() {
  const save = useSetGoal()
  const { units } = useUnits()
  const [period, setPeriod] = useState<GoalPeriod>('week')
  const [measure, setMeasure] = useState<GoalMeasure>('time')
  const [target, setTarget] = useState('')
  const [error, setError] = useState('')
  const [saved, setSaved] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    const result = targetValue(measure, target, units)
    if ('error' in result) return setError(result.error)
    setError('')
    setSaved('')
    save.mutate(
      { period, measure, target: result.target },
      {
        onSuccess: () => {
          setTarget('')
          const amount = goalAmount(measure, result.target, units)
          setSaved(`Set the ${goalPhrase({ period, measure })} goal: ${amount}.`)
        },
      },
    )
  }

  return (
    <form onSubmit={submit} className="inline-form" data-testid="goal-form" noValidate>
      <label>
        Period
        <select value={period} onChange={(e) => setPeriod(e.target.value as GoalPeriod)}>
          {PERIODS.map((p) => (
            <option key={p.id} value={p.id}>
              {p.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Measure
        <select value={measure} onChange={(e) => setMeasure(e.target.value as GoalMeasure)}>
          {MEASURES.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Target ({targetUnit(measure, units)})
        <input
          type="number"
          min={0}
          step="any"
          value={target}
          onChange={(e) => setTarget(e.target.value)}
        />
      </label>
      <button type="submit" disabled={save.isPending}>
        Set goal
      </button>
      <div aria-live="polite" className="form-status">
        {(error || save.isError) && (
          <p role="alert" data-testid="form-error">
            {error || save.error?.message}
          </p>
        )}
        {saved && !error && <p data-testid="form-notice">{saved}</p>}
      </div>
    </form>
  )
}
