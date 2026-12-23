// Run pinned TypeScript services with Khatwa's own in-memory PostgreSQL test driver.
import { registerHooks } from "node:module";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [root, runtime] = process.argv.slice(2);
const url = (base, path) => pathToFileURL(resolve(base, path)).href;
const src = (name) => url(root, "src/server/" + name + ".ts");
registerHooks({
  resolve(name, context, next) {
    if (name === "luxon")
      name = url(runtime, "node_modules/luxon/build/es6/luxon.mjs");
    else if (name === "@electric-sql/pglite")
      name = url(runtime, "node_modules/@electric-sql/pglite/dist/index.js");
    else if (name.startsWith("@server/")) name = src(name.slice(8));
    else if (
      context.parentURL?.endsWith(".ts") &&
      name.startsWith(".") &&
      !name.endsWith(".ts")
    )
      name += ".ts";
    return next(name, context);
  },
});
const { freshDb } = await import(url(root, "tests/pg.ts"));
const { habitRepo } = await import(src("persistence/habitRepo"));
const { goalRepo } = await import(src("persistence/goalRepo"));
const { occurrenceRepo } = await import(src("persistence/occurrenceRepo"));
const { goalService } = await import(src("application/goalService"));
const { habitService } = await import(src("application/habitService"));
const { scheduleService } = await import(src("application/scheduleService"));

const now = new Date("2026-01-06T09:00:00Z");
const settings = {
  timezone: async () => "UTC",
  all: async () => ({
    provisionHorizonDays: 5,
    calendarMirrorEnabled: true,
    notifyUpcoming: false,
  }),
  getFlag: async () => "study",
};
const engine = {
  refresh: async () => {},
  streakFor: async () => ({ current: 0 }),
};
const session = (name, days, scheduledTime, targetMinutes = 30) => ({
  name,
  days,
  scheduledTime,
  targetMinutes,
  rationale: "fixture",
});

async function probe(alternate) {
  const db = await freshDb();
  const habits = habitRepo(db),
    occurrences = occurrenceRepo(db);
  const schedule = scheduleService({ db, habits, occurrences, settings });
  const edits = habitService({
    db,
    habits,
    occurrences,
    settings,
    schedule,
    engine,
  });
  const goals = goalService({
    db,
    goals: goalRepo(db),
    habitRepo: habits,
    settings,
    habits: edits,
    engine,
    todoRepo: { listByGoal: async () => [] },
  });
  const commit = (sessions, budget = null) =>
    goals.commit(
      {
        title: "Study",
        description: null,
        targetDate: null,
        weeklyMinutesBudget: budget,
      },
      { sessions, mindMap: [], resources: [], roadmap: [], milestones: [] },
      now,
    );
  const rows = () =>
    db
      .prepare(
        "SELECT habit_id,date,scheduled_time,target_minutes,status FROM occurrence ORDER BY habit_id,date",
      )
      .all();
  const audit = [];
  const before = async () => {
    result.before = await rows();
    result.habitsBefore = (await habits.list()).map(({ id, name }) => ({
      id,
      name,
    }));
    audit.length = 0;
  };
  const result = { audit };
  const ensure = occurrences.ensure;
  occurrences.ensure = async (id, date, time, minutes) => {
    const prior = await occurrences.getByHabitDate(id, date);
    await ensure(id, date, time, minutes);
    const after = await occurrences.getByHabitDate(id, date);
    audit.push({
      id,
      date,
      time,
      minutes,
      change: !prior
        ? "insert"
        : prior.scheduledTime !== after.scheduledTime ||
            prior.targetMinutes !== after.targetMinutes
          ? "changed"
          : "unchanged",
    });
  };
  // Expansion includes yesterday. Seed the entire Monday-Sunday window first.
  await commit([session("Daily", [1, 2, 3, 4, 5, 6, 7], "07:45")]);
  await schedule.expandHorizon(now);
  await before();
  await schedule.expandHorizon(now);
  if (alternate) {
    // Simulate losing the habit identity on the second sync.
    const [original] = await habits.list();
    await edits.create({ ...original }, now);
  }
  await schedule.expandHorizon(now);
  result.after = await rows();
  result.habitsAfter = (await habits.list()).map(({ id, name }) => ({
    id,
    name,
  }));
  result.goalCount = (
    await db.prepare("SELECT count(*) AS total FROM goal").get()
  ).total;
  return result;
}

const output = JSON.stringify([await probe(false), await probe(true)]);
process.stdout.write(output + "\n", () => process.exit(0));
