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
