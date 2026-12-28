import test from "node:test";
import assert from "node:assert/strict";
import router from "../src/router.ts";
import { centers, commonNav } from "../src/navigation.ts";
import { stopTsr } from "../src/stopTsr.ts";

test("navigation resolves and legacy filters survive redirects", async () => {
  for (const record of router.getRoutes()) {
    if (record.components) record.components.default = {};
  }
  for (const {to} of [...centers, ...commonNav, ...centers.flatMap(c => c.links)]) {
    assert.ok(router.resolve(to).matched.length, to);
  }
  for (const [source, target] of [
    ["/", "/"],
    ["/?country=BR", "/warehouse?country=BR"],
    ["/delivery?job=a&country=BR#x", "/tasks?job=a&country=BR&delivery=1#x"],
    ["/warehouse?tab=datasets&module=TSR", "/tasks?tab=datasets&module=TSR&output=1"],
    ["/warehouse?tab=clips&project=p", "/cleaning?tab=clips&project=p"],
    ["/cleaning?selection=a&country=RO", "/workbench/prepare?selection=a&country=RO"],
    ["/quality/a?country=BR", "/quality/a?country=BR"],
  ]) {
    await router.push(source);
    assert.equal(router.currentRoute.value.fullPath, target);
  }
});

test("TSR stop requires explicit confirmation for one job", async t => {
  let response;
  const request = t.mock.method(globalThis, "fetch", async () => response);
  for (const [body, status, expected] of [
    [{ killed: true }, 200, true],
    [{ ok: true, accepted: true }, 202, false],
    [{ killed: true }, 500],
    [{ ok: true }, 200],
    [{ accepted: true }, 200],
    [{ killed: "true", ok: true, accepted: 1 }, 200],
    [null, 200],
  ]) {
    response = Response.json(body, { status });
    if (expected === undefined) await assert.rejects(stopTsr("job-a"));
    else assert.equal(await stopTsr("job-a"), expected);
    const [url, options] = request.mock.calls.at(-1).arguments;
    assert.equal(url, "/api/kill");
    assert.equal(options.method, "POST");
    assert.equal(options.headers["Content-Type"], "application/json");
    assert.deepEqual(JSON.parse(options.body), { id: "job-a", module: "TSR" });
  }
});

import { effectScope, ref } from "vue";
import { setImmediate as tick } from "node:timers/promises";
import { ratio, replacementRate, useQualityReport } from "../src/qualityReport.ts";

test("extensions have root-relative static URLs", () => {
  assert.deepEqual(centers.filter(c => c.extension).map(c => [c.to, c.extension.href]), [
    ["/warehouse", "/static/eu-cz-gps/index.html"],
    ["/mining", "/static/tsr-loop/index.html"],
    ["/simulation", "/static/tsr-loop/index.html"],
  ]);
});

test("zero numerator stays zero, zero denominator is undefined", () => {
  assert.equal(replacementRate({ ok: 0, n: 9, total: 10 }), 0);
  assert.equal(replacementRate({ ok: 3, total: 0, frames: 8 }), null);
  assert.equal(replacementRate({ n: 2, frames: 4 }), 0.5);
  assert.equal(ratio(0, 10), 0);
  assert.equal(ratio(null, 10), null);
});

test("late reports cannot overwrite current job and invalid reviews never become zero", async t => {
  const scope = effectScope();
  t.after(() => scope.stop());
  const job = ref("old");
  const requests = [];
  t.mock.method(globalThis, "fetch", url => new Promise(resolve => requests.push({ url, resolve })));
  const report = scope.run(() => useQualityReport(job));
  const valid = { ok: true, counts: { approved: 0, pending: 0, issue: 0 }, reviews: {} };
  job.value = "current";
  requests[2].resolve(Response.json({ job: "current", ok: 0 }));
  requests[3].resolve(Response.json(valid));
  await tick();
  requests[0].resolve(Response.json({ job: "old" }));
  requests[1].resolve(Response.json({ ok: false }));
  await tick();
  assert.equal(report.detail.value.job, "current");
  assert.deepEqual(report.counts.value, valid.counts);
  assert.equal(report.reviewError.value, "");
  for (const response of [Response.json(valid, { status: 500 }), Response.json({ ...valid, ok: false }),
      Response.json({ ...valid, counts: {} }),
      Response.json({ ...valid, reviews: { frame: { status: "issue" } } }), new Response("invalid")]) {
    job.value += "a";
    assert.deepEqual(report.detail.value, {});
    assert.equal(report.counts.value, null);
    requests.at(-2).resolve(Response.json({ job: job.value }));
    requests.at(-1).resolve(response);
    await tick();
    assert.equal(report.detail.value.job, job.value);
    assert.equal(report.counts.value, null);
    assert.match(report.reviewError.value, /不可用/);
  }
});

test("TSR stop preserves backend reasons on HTTP errors", async t => {
  const responses = [Response.json({ error: "任务不属于此模块" }, { status: 409 }),
    new Response("queue offline", { status: 503 })];
  t.mock.method(globalThis, "fetch", async () => responses.shift());
  await assert.rejects(stopTsr("job-a"), /409.*任务不属于此模块.*已保留/);
  await assert.rejects(stopTsr("job-a"), /503.*queue offline.*已保留/);
});

import { createPinia } from "pinia";
import { stopLabel, useTasksStore } from "../src/stores/tasks.ts";

test("historical TSR outputs preserve lifecycle and stopping stays in the active queue", async t => {
  const store = useTasksStore(createPinia());
  const states = ["running", "queued", "stopping", "stopped", "failed"];
  const jobs = states.map(state => ({ job: state, n: 15 }));
  const summary = {
    manual: { tsr: states.map(state => ({ id: state, state, n: 0 })) },
    outputs: jobs.map(({job}) => ({ job, module: "TSR", frames: 15 })),
  };
  t.mock.method(globalThis, "fetch", async url =>
    Response.json(url === "/api/tasks/summary" ? summary : { jobs }));
  await store.fetchAll();
  assert.equal(store.error, "");
  for (const state of states) {
    const row = store.tasks.find(task => task.job === state);
    assert.equal(row.state, state === "failed" ? "done" : state);
    assert.equal(row.outputFrames, 15);
  }
  assert.deepEqual(store.activeQueue.map(t => t.state), ["running", "stopping", "queued"]);
  assert.equal(stopLabel("stopping"), "正在停止");
  assert.equal(stopLabel("stopped"), "已停止");
  assert.equal(stopLabel("running"), "");
  summary.manual.tsr[2].state = "stopped";
  await store.fetchAll();
  assert.equal(store.tasks.find(task => task.job === "stopping").state, "stopped");
  assert.equal(store.activeCount, 2);
});
