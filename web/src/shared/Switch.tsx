import { useId } from 'react'

// An on/off switch: a button announced as a switch, with its label as its name. An optional
// hint shows as a tooltip on hover and keyboard focus, and is read as its description.
type Props = {
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
  hint?: string
}

export function Switch({ label, checked, onChange, hint }: Props) {
  const hintId = useId()
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-describedby={hint ? hintId : undefined}
      className="switch"
      onClick={() => onChange(!checked)}
    >
      <span className="track" aria-hidden="true" />
      {label}
      {hint && (
        // Hidden from the name (text inside a button would join it); still its description.
        <span id={hintId} className="tooltip" aria-hidden="true">
          {hint}
        </span>
      )}
    </button>
  )
}
