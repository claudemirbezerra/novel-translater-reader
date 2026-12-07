// Position saves of one work go to the server one at a time, in the order made.
// Without this an older PUT can answer after a newer one and move the reading point
// backwards. The queue lives at module level so it also covers a reader that was
// closed and reopened while a save was still in flight.

import { savePosition } from './client'
import type { Position } from './types'

const tails = new Map<string, Promise<unknown>>()

// Resolves with the saved position, or null when the save failed. It never rejects:
// a failed save must not stop the saves queued behind it.
export function queuePositionSave(workId: string, position: Position): Promise<Position | null> {
  const run = (tails.get(workId) ?? Promise.resolve()).then(async () => {
    try {
      return (await savePosition(workId, position)) ?? position
    } catch {
      return null
    }
  })
  tails.set(workId, run)
  return run
}
