import { useState, type DragEvent, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router'
import { useImport, type ImportResult } from '../api/imports'
import { useNewRecords } from '../api/records'
import { usePageTitle } from '../app/usePageTitle'
import { bestsList } from '../shared/records'
import { useUnits } from '../shared/units'

const ACCEPTED = /\.(fit|zip)$/i
// The most rides the server looks for new bests among at once.
const MAX_BEST_CHECK = 500

export function ImportPage() {
  usePageTitle('Import rides')
  const [files, setFiles] = useState<File[]>([])
  const [dragging, setDragging] = useState(false)
  const upload = useImport()

  function choose(list: FileList | null) {
    setFiles(list ? [...list] : [])
    upload.reset()
  }

  function drop(event: DragEvent) {
    event.preventDefault()
    setDragging(false)
    choose(event.dataTransfer.files)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (files.length) upload.mutate({ files })
  }

  // Uploads again the chosen files that held deleted rides (a zip as a whole), this time
  // importing those rides.
  function importDeleted(result: ImportResult) {
    const names = new Set(result.deleted.map((o) => o.file.split(':')[0]))
    upload.mutate({ files: files.filter((file) => names.has(file.name)), includeDeleted: true })
  }

  const skippedTypes = files.filter((file) => !ACCEPTED.test(file.name)).length

  return (
    <>
      <h1>Import rides</h1>
      <p>
        Add <code>.fit</code> files, or <code>.zip</code> archives such as a Garmin Connect export.
        Rides already in the library are recognised and skipped, so importing the same files again
        is safe.
      </p>
      <form onSubmit={submit} className="import-form" data-testid="import-form">
        <div
          className={dragging ? 'dropzone dragging' : 'dropzone'}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={drop}
        >
          <label htmlFor="import-files">Choose .fit or .zip files</label>
          <input
            id="import-files"
            type="file"
            multiple
            accept=".fit,.zip"
            onChange={(e) => choose(e.target.files)}
          />
          <p className="hint">or drop them here</p>
        </div>
        {files.length > 0 && (
          <p data-testid="chosen-files">
            {files.length} {files.length === 1 ? 'file' : 'files'} chosen
            {skippedTypes > 0 && ` (${skippedTypes} not .fit or .zip)`}
          </p>
        )}
        <button type="submit" disabled={!files.length || upload.isPending}>
          {upload.isPending ? 'Importing…' : 'Import'}
        </button>
      </form>

      <div aria-live="polite">
        {upload.isError && (
          <p role="alert" data-testid="form-error">
            The import failed: {upload.error.message}
          </p>
        )}
        {upload.data && (
          <Results
            result={upload.data}
            busy={upload.isPending}
            onImportDeleted={() => importDeleted(upload.data)}
          />
        )}
      </div>
    </>
  )
}

type ResultsProps = { result: ImportResult; busy: boolean; onImportDeleted: () => void }

function Results({ result, busy, onImportDeleted }: ResultsProps) {
  const counts = [
    `Imported ${result.imported.length}`,
    `already in library ${result.duplicates.length}`,
    `skipped ${result.skipped.length}`,
    `failed ${result.failed.length}`,
    ...(result.deleted.length ? [`deleted before ${result.deleted.length}`] : []),
  ]
  return (
    <section aria-labelledby="results-heading" data-testid="import-results">
      <h2 id="results-heading">Results</h2>
      <p data-testid="import-summary">{counts.join(', ')}.</p>
      {result.imported.length > 0 && (
        <Outcomes title="Imported" testId="imported-files">
          {result.imported.map((o) => (
            <li key={o.file}>
              <Link to={`/rides/${o.detail}`}>{o.file}</Link>
            </li>
          ))}
        </Outcomes>
      )}
      {result.imported.length > 0 && <NewBests ids={result.imported.map((o) => o.detail)} />}
      {(
        [
          ['Already in library', 'duplicate-files', result.duplicates],
          ['Skipped', 'skipped-files', result.skipped],
          ['Failed', 'failed-files', result.failed],
        ] as const
      ).map(
        ([title, testId, outcomes]) =>
          outcomes.length > 0 && (
            <Outcomes key={title} title={title} testId={testId}>
              {outcomes.map((o) => (
                <li key={o.file}>
                  {o.file}: {title === 'Already in library' ? 'already imported' : o.detail}
                </li>
              ))}
            </Outcomes>
          ),
      )}
      {result.deleted.length > 0 && (
        <>
          <Outcomes title="Rides you deleted" testId="deleted-files">
            {result.deleted.map((o) => (
              <li key={o.file}>
                {o.file}: {o.detail}
              </li>
            ))}
          </Outcomes>
          <p>
            They were left out so deleted rides stay deleted.{' '}
            <button type="button" disabled={busy} onClick={onImportDeleted}>
              Import them anyway
            </button>
          </p>
        </>
      )}
    </section>
  )
}

// The library bests the imported rides hold now. A big import (a backfill) isn't checked:
// each ride's page shows its records.
function NewBests({ ids }: { ids: string[] }) {
  const tooMany = ids.length > MAX_BEST_CHECK
  const found = useNewRecords(tooMany ? [] : ids)
  const { units } = useUnits()
  if (tooMany) return <p>Records are shown on each ride's page.</p>
  if (!found.data || found.data.rides.length === 0) return null
  return (
    <>
      <Outcomes title="New bests in the library" testId="new-bests">
        {found.data.rides.map((r) => (
          <li key={r.ride_id}>
            <Link to={`/rides/${r.ride_id}`}>{r.name}</Link>: {bestsList(r.items, units)}
          </li>
        ))}
      </Outcomes>
      {!found.data.routes_checked && (
        <p className="muted">
          Routes weren't checked for so many rides; each ride's page shows its route records.
        </p>
      )}
    </>
  )
}

function Outcomes(props: { title: string; testId: string; children: ReactNode }) {
  return (
    <>
      <h3>{props.title}</h3>
      <ul data-testid={props.testId}>{props.children}</ul>
    </>
  )
}
