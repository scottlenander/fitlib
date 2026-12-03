import { useId, type ReactNode } from 'react'

// A part of a page section under its own h3, indented beneath the section's h2 so the page
// reads as an outline.
export function Subsection(props: { title: string; children: ReactNode; testId?: string }) {
  const id = useId()
  return (
    <section className="subsection" aria-labelledby={id} data-testid={props.testId}>
      <h3 id={id}>{props.title}</h3>
      {props.children}
    </section>
  )
}
