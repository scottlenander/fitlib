import { useStreetMap } from '../map/streetMap'
import { useUnits } from '../shared/units'
import { Switch } from '../shared/Switch'
import { ThemeToggle } from '../shared/ThemeToggle'

// The display settings on the Settings page: light or dark (also in the header), units, and
// the street map under outdoor routes.
export function DisplaySwitches() {
  const { units, setUnits } = useUnits()
  const [streetMap, setStreetMap] = useStreetMap()
  return (
    <>
      <div className="setting">
        <span>Theme</span>
        <ThemeToggle />
      </div>
      <Switch
        label="Metric units"
        checked={units === 'metric'}
        onChange={(on) => setUnits(on ? 'metric' : 'imperial')}
      />
      <Switch label="Street map under outdoor routes" checked={streetMap} onChange={setStreetMap} />
      <p className="hint" id="street-map-hint">
        Loads map images from OpenStreetMap, which sees the areas you look at. Off, nothing leaves
        this computer.
      </p>
    </>
  )
}
