// Where a ride's local time came from, said in a sentence for the ride page.

export type TimeZoneSource = 'device' | 'file_name' | 'default' | 'none'

// The sentence, and the words leading to a link to Settings (where the default time zone is
// chosen): "<text> <settings> Settings." Nothing when the file gave the local time (from the
// device or its name): the start time is simply right.
export function timeZoneNote(
  source: TimeZoneSource,
  defaultZone: string | null | undefined,
): { text: string; settings: string } | null {
  switch (source) {
    case 'device':
    case 'file_name':
      return null
    case 'default':
      return {
        text: `Time zone: your default (${(defaultZone ?? 'unknown').replaceAll('_', ' ')}), as the file doesn't say.`,
        settings: 'Change it in',
      }
    default:
      return {
        text: "Shown in UTC: the file doesn't say where it was ridden.",
        settings: 'Set a default time zone in',
      }
  }
}
