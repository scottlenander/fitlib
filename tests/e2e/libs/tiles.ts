import type { Page } from '@playwright/test'

// OpenStreetMap's map images: answered by the test, never fetched.
const TILES = 'https://tile.openstreetmap.org/**'
// A 1x1 transparent PNG.
const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=',
  'base64',
)

// Counts requests for map images, answering each with a blank image.
export async function countTiles(page: Page): Promise<{ count: number }> {
  const tiles = { count: 0 }
  await page.route(TILES, (route) => {
    tiles.count += 1
    return route.fulfill({ contentType: 'image/png', body: PNG })
  })
  return tiles
}
