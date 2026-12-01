import { Link } from 'react-router'
import type { RecordOut } from '../api/records'
import type { RideDetail } from '../api/rides'
import * as f from '../shared/format'
import { recordDetail, recordTitle, recordValue } from '../shared/records'
import { useUnits } from '../shared/units'

// The records a ride holds, now or when it was ridden, each with the ride it beat or that has
// beaten it since. Shown only when it holds any.
export function RideRecords({ ride, records }: { ride: RideDetail; records: RecordOut[] }) {
  const { units } = useUnits()
  if (records.length === 0) return null
  return (
    <section aria-labelledby="records-heading" data-testid="records">
      <h2 id="records-heading">Records</h2>
      <ul className="records">
        {records.map((r) => {
          const detail = recordDetail(r, units)
          return (
            <li key={`${r.kind}-${r.duration_s ?? ''}`} data-testid="record">
              <strong>{recordTitle(r)}</strong>: {recordValue(r.kind, r.value, units)}
              {r.kind === 'route_speed' && ` in ${f.duration(ride.moving_s)}`}
              {detail && (
                <>
                  {r.beaten_by ? '; ' : ', '}
                  {detail.text} (<Link to={`/rides/${detail.ride.id}`}>{detail.ride.name}</Link>)
                </>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
