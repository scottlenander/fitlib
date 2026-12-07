import { useId, type ReactNode } from 'react'

// A group of labelled figures ("Distance: 19.9 mi"), shown as cards. A note can hold a link,
// e.g. to the ride a figure came from. A hint says how a figure is worked out: a tooltip on the
// label, on hover and keyboard focus, read as the label's description.
export type Stat = { label: string; value: string; note?: ReactNode; hint?: string }

export function Stats({ stats, testId }: { stats: Stat[]; testId?: string }) {
  return (
    <dl className="stats" data-testid={testId}>
      {stats.map((stat) => (
        <StatCard key={stat.label} stat={stat} />
      ))}
    </dl>
  )
}

// Sets of cards, each starting its own row, so related figures read together. Empty sets are
// left out.
export function StatGroups({ groups, testId }: { groups: Stat[][]; testId: string }) {
  return (
    <div className="stat-groups" data-testid={testId}>
      {groups
        .filter((group) => group.length > 0)
        .map((group) => (
          <Stats key={group[0]?.label} stats={group} />
        ))}
    </div>
  )
}

function StatCard({ stat }: { stat: Stat }) {
  const hintId = useId()
  return (
    <div className="stat" data-testid="stat">
      {stat.hint ? (
        // Focusable so keyboard users can show the hint too.
        <dt className="has-hint" tabIndex={0} aria-describedby={hintId}>
          {/* Its own element, so the label can be found apart from the tooltip. */}
          <span data-testid="stat-label">{stat.label}</span>
          {/* Hidden from the label's name; still its description. */}
          <span id={hintId} className="tooltip" aria-hidden="true">
            {stat.hint}
          </span>
        </dt>
      ) : (
        <dt>
          <span data-testid="stat-label">{stat.label}</span>
        </dt>
      )}
      <dd>
        {stat.value}
        {stat.note && <span className="stat-note"> {stat.note}</span>}
      </dd>
    </div>
  )
}
