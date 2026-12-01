import { Link } from 'react-router'
import { useGoals, type Goal } from '../api/goals'
import * as f from '../shared/format'
import { useUnits } from '../shared/units'
import { goalAmount, goalName, progressText, recordText } from './goalText'

// At the top of Trends: each goal's amount this week or month, its last periods met or
// missed, and its streak. Goals don't follow the page's date range: they're always about now.
// Shown only when goals are set.
export function GoalsSection() {
  const goals = useGoals()
  const items = goals.data?.items ?? []
  if (items.length === 0) return null
  return (
    <section aria-labelledby="goals-heading" data-testid="goals">
      <h2 id="goals-heading">Goals</h2>
      <ul className="goals">
        {items.map((g) => (
          <GoalRow key={`${g.period}-${g.measure}`} goal={g} />
        ))}
      </ul>
      <p className="hint">
        <Link to="/settings">Change goals in Settings</Link>
      </p>
    </section>
  )
}

function GoalRow({ goal }: { goal: Goal }) {
  const { units } = useUnits()
  const name = goalName(goal)
  const done = Math.round((goal.amount / goal.target) * 100)
  const record = recordText(goal)
  return (
    <li data-testid="goal">
      <p className="goal-line">
        <strong>{name}</strong>:{' '}
        <span data-testid="goal-progress">{progressText(goal, units)}</span>
        {goal.met && <span className="goal-met"> · Met</span>}
      </p>
      <progress
        max={goal.target}
        value={Math.min(goal.amount, goal.target)}
        aria-label={`${name}: ${done} % done`}
      />
      {goal.history.length > 0 && (
        <ol className="goal-history" aria-label={`Last ${goal.period}s, oldest first`}>
          {goal.history.map((r) => {
            const when = goal.period === 'week' ? `Week of ${f.day(r.start)}` : f.month(r.start)
            const text = `${when}: ${goalAmount(goal.measure, r.amount, units)}, ${r.met ? 'met' : 'missed'}`
            return (
              <li key={r.start} className={r.met ? 'met' : 'missed'} title={text}>
                <span className="visually-hidden">{text}</span>
              </li>
            )
          })}
        </ol>
      )}
      {record && (
        <p className="hint" data-testid="goal-record">
          {record}
        </p>
      )}
    </li>
  )
}
