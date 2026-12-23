import { registerHooks } from 'node:module'
import { pathToFileURL } from 'node:url'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

// Resolve the app's bundler-style import without editing the pinned TypeScript.
registerHooks({
  resolve(specifier, context, next) {
    return next(specifier === './scheduleConflicts' ? specifier + '.ts' : specifier, context)
  }
})
const source = name => import(pathToFileURL(resolve(process.argv[2], 'src/server/ai', name + '.ts')))
const { fitToBudget } = await source('planRepair')
const { findInternalConflicts, findScheduleConflicts } = await source('scheduleConflicts')
const { sessions, occupied, budget } = JSON.parse(readFileSync(0, 'utf8'))
const plan = fitToBudget(sessions, budget)?.sessions ?? sessions
const conflicts = [...findScheduleConflicts(plan, occupied), ...findInternalConflicts(plan)]
console.log(JSON.stringify({
  sessions: plan, occupied,
  conflicts: conflicts.flatMap(c => c.days.map(day => [c.session, c.against, day]))
}))
