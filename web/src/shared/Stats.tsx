import { useId, type ReactNode } from 'react'
import { AboutFigure } from './AboutFigure'
import type { FigureGuide } from './figureGuide'

// A group of labelled figures ("Distance: 19.9 mi"), shown as cards. A note can hold a link,
// e.g. to the ride a figure came from. A hint says how a figure is worked out: a tooltip on the
// label, on hover and keyboard focus, read as the label's description. A guide adds an ⓘ button
// opening a popover with what the figure means, how to read it and its formula; the button
// then carries the hint.
export type Stat = {
  label: string
  value: string
  note?: ReactNode
  hint?: string
  about?: FigureGuide
}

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
      {stat.about ? (
        // Hover over the label still shows the hint; keyboard focus goes to the button.
        <dt className={stat.hint ? 'has-hint with-about' : 'with-about'}>
          <span data-testid="stat-label">{stat.label}</span>
          <AboutFigure label={stat.label} hint={stat.hint} guide={stat.about} />
        </dt>
      ) : stat.hint ? (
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
