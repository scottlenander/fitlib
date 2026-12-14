import type { Locator, Page } from '@playwright/test'

// A group of labelled figures shown as cards ("Distance 19.9 mi"), on the ride, Settings and
// Trends pages.
export class Stats {
  readonly page: Page
  readonly root: Locator
  readonly terms: Locator
  // The label texts alone, without any tooltip.
  readonly labels: Locator

  constructor(page: Page, testId: string) {
    this.page = page
    this.root = page.getByTestId(testId)
    this.terms = this.root.getByRole('term')
    this.labels = this.root.getByTestId('stat-label')
  }

  // The value shown for a label, e.g. value('Distance') → "19.9 mi".
  value(label: string): Locator {
    return this.root
      .getByTestId('stat')
      .filter({ has: termFor(this.page.getByRole('term'), this.page, label) })
      .getByRole('definition')
  }

  // A card's label; one with a tooltip has it as its description, shown on hover and focus.
  label(label: string): Locator {
    return termFor(this.terms, this.page, label)
  }

  // A card's ⓘ button ("About IF"), opening its popover. It carries the card's tooltip as its
  // description.
  about(label: string): Locator {
    return this.root.getByRole('button', { name: `About ${label}`, exact: true })
  }

  // The open popover about a figure, named by its title, e.g. "IF (Intensity Factor)".
  popover(title: string): Locator {
    return this.page.getByRole('dialog', { name: title, exact: true })
  }

  // The popover table's row for the range the figure falls in.
  currentRange(popover: Locator): Locator {
    return popover.locator('tr[aria-current="true"]')
  }
}

// The labels among `terms` reading `label`. One with a tooltip holds the label text in its own
// element beside the tooltip, so it's matched by that exact text.
function termFor(terms: Locator, page: Page, label: string): Locator {
  return terms
    .filter({ has: page.getByText(label, { exact: true }) })
    .or(terms.filter({ hasText: new RegExp(`^${label}$`) }))
}
