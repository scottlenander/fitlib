import { useEffect, useId, useRef } from 'react'
import type { FigureGuide } from './figureGuide'

const GAP = 6
const EDGE = 8

// The ⓘ button on a card and the popover it opens: what the figure means, how to read it and
// how it's worked out. It opens on click, tap or Enter and stays open while you read; Escape, a
// click outside or the button again closes it. The button also carries the card's short hint,
// shown on hover and focus and read as its description.
export function AboutFigure({
  label,
  hint,
  guide,
}: {
  label: string
  hint?: string
  guide: FigureGuide
}) {
  const id = useId()
  const button = useRef<HTMLButtonElement>(null)
  const popover = useRef<HTMLDivElement>(null)

  // React doesn't pass a popover's toggle events on, so they're listened for here. It's placed
  // once shown (its size is known only then), hidden until then so it never flashes elsewhere.
  useEffect(() => {
    const panel = popover.current
    if (!panel) return

    // Under the button, kept inside the window; above it when there's no room below.
    function place() {
      const anchor = button.current?.getBoundingClientRect()
      if (!anchor || !panel) return
      const { width, height } = panel.getBoundingClientRect()
      const left = Math.min(Math.max(anchor.left, EDGE), window.innerWidth - width - EDGE)
      const below = anchor.bottom + GAP
      const top =
        below + height > window.innerHeight - EDGE && anchor.top - GAP - height >= EDGE
          ? anchor.top - GAP - height
          : below
      panel.style.left = `${Math.max(left, EDGE)}px`
      panel.style.top = `${Math.max(top, EDGE)}px`
    }

    function beforeToggle(event: Event) {
      if ((event as ToggleEvent).newState === 'open') panel!.style.visibility = 'hidden'
    }

    function toggle(event: Event) {
      if ((event as ToggleEvent).newState === 'open') {
        place()
        panel!.style.visibility = ''
        panel!.focus()
        window.addEventListener('scroll', place, true)
        window.addEventListener('resize', place)
      } else {
        window.removeEventListener('scroll', place, true)
        window.removeEventListener('resize', place)
        // Back to the button when the focus was in the popover (closed with Escape, say).
        const active = document.activeElement
        if (active === document.body || panel!.contains(active)) button.current?.focus()
      }
    }

    panel.addEventListener('beforetoggle', beforeToggle)
    panel.addEventListener('toggle', toggle)
    return () => {
      panel.removeEventListener('beforetoggle', beforeToggle)
      panel.removeEventListener('toggle', toggle)
      window.removeEventListener('scroll', place, true)
      window.removeEventListener('resize', place)
    }
  }, [])

  return (
    <>
      <button
        ref={button}
        type="button"
        className="about-button"
        popoverTarget={`${id}-about`}
        aria-label={`About ${label}`}
        aria-describedby={hint ? `${id}-hint` : undefined}
      >
        <span className="about-i" aria-hidden="true">
          i
        </span>
        {hint && (
          // Hidden from the button's name; still its description.
          <span id={`${id}-hint`} className="tooltip" aria-hidden="true">
            {hint}
          </span>
        )}
      </button>
      <div
        ref={popover}
        id={`${id}-about`}
        popover="auto"
        role="dialog"
        aria-labelledby={`${id}-title`}
        className="about-figure"
        tabIndex={-1}
        data-testid="figure-about"
      >
        {/* Not a heading: the popover sits inside the card's <dt>, where headings aren't allowed. */}
        <p id={`${id}-title`} className="about-title">
          {guide.title}
        </p>
        <p>{guide.what}</p>
        {guide.rows && guide.rows.length > 0 && (
          <table>
            <caption>{guide.rowsHeading ?? 'How to read it'}</caption>
            <tbody>
              {guide.rows.map((row, index) => {
                const current = index === guide.current
                return (
                  <tr
                    key={row.range}
                    className={current ? 'current' : undefined}
                    aria-current={current ? 'true' : undefined}
                  >
                    <th scope="row">{row.range}</th>
                    <td>
                      {row.meaning}
                      {current && <span className="visually-hidden"> (this one)</span>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
        {guide.formula && (
          <p>
            <strong>Formula:</strong> {guide.formula}
            {guide.worked && (
              <>
                <br />
                <span className="worked">{guide.worked}</span>
              </>
            )}
          </p>
        )}
        {!guide.formula && guide.worked && <p className="worked">{guide.worked}</p>}
        {guide.use && (
          <p>
            <strong>Using it:</strong> {guide.use}
          </p>
        )}
        {guide.note && <p className="hint">{guide.note}</p>}
      </div>
    </>
  )
}
