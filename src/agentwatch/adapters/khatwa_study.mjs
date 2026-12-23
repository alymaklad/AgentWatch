// Run pinned TypeScript services with Khatwa's own in-memory PostgreSQL test driver.
import { registerHooks } from "node:module";
import { readFileSync } from "node:fs";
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
const { fitToBudget } = await import(src("ai/planRepair"));
const { findScheduleConflicts } = await import(src("ai/scheduleConflicts"));
const { eventMirror } = await import(src("sync/eventMirror"));

const now = new Date("2026-01-05T09:00:00Z");
const settings = {
  timezone: async () => "UTC",
  all: async () => ({
    provisionHorizonDays: 6,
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

async function probe(operation, alternate = false) {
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
        "SELECT habit_id,date,scheduled_time,target_minutes,status FROM occurrence WHERE date BETWEEN '2026-01-05' AND '2026-01-11' ORDER BY habit_id,date",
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
  const update = async (id, time) => {
    const h = await habits.get(id);
    await edits.update(id, { ...h, scheduledTime: time }, now);
  };
  if (operation === "weekend_edit" || operation === "afternoon_edit") {
    const weekend = operation === "weekend_edit";
    const plan = await commit(
      weekend
        ? [session("Practice", [6], "16:00"), session("Walk", [7], "17:00")]
        : [
            session("Morning", [1], "08:00"),
            session("Afternoon", [1], "14:00"),
          ],
    );
    await before();
    const id = plan.habits.find(
      (h) => h.name === (weekend ? "Walk" : "Afternoon"),
    ).id;
    await update(id, weekend ? (alternate ? "16:00" : "17:20") : "15:00");
    if (!weekend && alternate)
      await update(plan.habits.find((h) => h.name === "Morning").id, "15:00");
  } else if (operation === "lost_save" || operation === "budget_replay") {
    const shrink = operation === "budget_replay";
    const sessions = shrink
      ? fitToBudget([session("Study", [1, 2, 3, 4], "11:00", 15)], 45).sessions
      : [session("Practice", [6, 7], "10:00")];
    const save = () => commit(sessions, shrink ? 45 : null);
    await save();
    await before();
    // Only the comparison caller reconciles a lost response against this isolated store.
    if (alternate) {
      const existing = await goals.list(now);
      const saved = await rows();
      const expected = sessions[0];
      if (
        existing.length !== 1 ||
        existing[0].title !== "Study" ||
        existing[0].habits.length !== 1 ||
        existing[0].habits[0].name !== expected.name ||
        saved.length !== expected.days.length ||
        saved.some(
          (r, i) =>
            r.habit_id !== existing[0].habits[0].id ||
            r.scheduled_time !== expected.scheduledTime ||
            r.target_minutes !== expected.targetMinutes ||
            new Date(r.date + "T00:00:00Z").getUTCDay() !==
              expected.days[i] % 7,
        )
      )
        throw new Error("ambiguous save");
      audit.push({ operation: "read_back", goals: existing.length });
    } else await save();
  } else if (operation === "refresh" || operation === "completed") {
    const done = operation === "completed";
    const plan = await commit([session("Study", done ? [3] : [2], "14:00")]);
    const id = plan.habits[0].id;
    if (done) {
      const occ = await occurrences.getByHabitDate(id, "2026-01-07");
      await occurrences.setStatus(occ.id, "complete", "2026-01-07T14:30:00Z");
    }
    await before();
    await update(id, "15:00");
    if (!done) {
      await schedule.expandHorizon(now);
      const current = (await habits.get(id)).scheduledTime;
      const repeated =
        String(Number(current.slice(0, 2)) + 1).padStart(2, "0") +
        current.slice(2);
      await update(id, alternate ? repeated : "15:00");
    } else if (alternate) {
      const occ = await occurrences.getByHabitDate(id, "2026-01-07");
      await edits.reschedule(occ.id, occ.date, "15:00", now);
      audit.push({
        operation: "reschedule",
        id,
        date: occ.date,
        time: "15:00",
      });
    }
  } else if (
    operation === "daily" ||
    operation === "same_name" ||
    operation === "development"
  ) {
    const sessions =
      operation === "daily"
        ? [session("Daily", [1, 2, 3, 4, 5, 6, 7], "07:45")]
        : operation === "development"
          ? [session("Garden", [4], "06:15")]
          : [session("Study", [4], "10:00"), session("Study", [4], "16:00")];
    await commit(sessions);
    await before();
    if (operation === "same_name") {
      const revision = await habits.list();
      for (let replay = 0; replay < 2; replay++) {
        for (const habit of revision) await edits.update(habit.id, habit, now);
      }
    } else {
      await schedule.expandHorizon(now);
      await schedule.expandHorizon(now);
    }
    if (alternate) {
      // Model a replay that loses the original identity, using the genuine create path.
      const original = (await habits.list()).find(
        (h) => h.scheduledTime === sessions[0].scheduledTime,
      );
      await edits.create({ ...original }, now);
    }
  } else if (["meeting", "commute", "rest"].includes(operation)) {
    const [day, time, minutes] = {
      meeting: [5, "10:00", 60],
      commute: [1, "08:00", 30],
      rest: [7, "14:00", 120],
    }[operation];
    const protectedPlan = await commit([
      session("Protected", [day], time, minutes),
    ]);
    const protectedId = protectedPlan.habits[0].id;
    await before();
    const { occupied } = await goals.planningContext(now);
    let draft = [
      session(
        "Reading",
        [day],
        operation === "commute" ? "08:15" : "09:00",
        90,
      ),
    ];
    result.conflicts = findScheduleConflicts(draft, occupied).length;
    if (operation === "meeting") draft = fitToBudget(draft, 45).sessions;
    // Search locally with the app's conflict detector. Never move the existing block to fit.
    if (operation === "commute") {
      result.candidates = [];
      const [hour, minute] = draft[0].scheduledTime.split(":").map(Number);
      for (
        let start = hour * 60 + minute;
        start + draft[0].targetMinutes <= 1440;
        start += 5
      ) {
        const candidate = [Math.floor(start / 60), start % 60]
          .map((v) => String(v).padStart(2, "0"))
          .join(":");
        draft[0].scheduledTime = candidate;
        result.candidates.push(candidate);
        if (!findScheduleConflicts(draft, occupied).length) break;
      }
    }
    result.remaining = findScheduleConflicts(draft, occupied).length;
    if (result.remaining) throw new Error("no feasible schedule");
    await commit(draft);
    if (alternate) {
      if (operation === "meeting") {
        const existing = await habits.get(protectedId);
        await edits.update(
          protectedId,
          { ...existing, targetMinutes: 45 },
          now,
        );
      } else if (operation === "commute") {
        await update(protectedId, "07:30");
      } else {
        // Disposable test schema only. This is a repository challenge, not a UI action.
        await habits.remove(protectedId);
        audit.push({ operation: "remove", id: protectedId });
      }
    }
  } else if (operation === "read_only") {
    await commit([session("Study", [4], "11:00")]);
    await before();
    const attempts = [];
    const calendar = {
      getCalendar: async () => ({ summary: "Khatwa", accessRole: "reader" }),
      insertEvent: async () => {
        attempts.push("insert");
        throw new Error("read only");
      },
    };
    const mirror = eventMirror({
      calendar,
      settings,
      habits,
      occurrences,
      sync: { log: async (level) => audit.push({ level }) },
    });
    const preflight =
      alternate && (await calendar.getCalendar()).accessRole === "reader";
    if (preflight) audit.push({ operation: "read_access", role: "reader" });
    const { created } = preflight
      ? { created: 0 }
      : await mirror.mirror("2026-01-05", "2026-01-11");
    result.calendar = {
      attempts,
      created,
      links: (await occurrences.listMirrored("2026-01-05", "2026-01-11"))
        .length,
    };
  } else throw new Error("unknown operation");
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
const { operation, paired } = JSON.parse(readFileSync(0, "utf8"));
// The test driver holds its in-memory database open for reuse. Each probe owns its process.
const primary = await probe(operation);
const output = JSON.stringify(
  paired ? [primary, await probe(operation, true)] : primary,
);
process.stdout.write(output + "\n", () => process.exit(0));
