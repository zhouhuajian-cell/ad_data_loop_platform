import test from "node:test";
import assert from "node:assert/strict";
import { Conflict, detail, exclusion, manifest, toggleVisible, useRequirements } from "../src/requirements.ts";

const quota = { real:2, synthetic:1, real_needed:1, synthetic_remaining:0, gap:1 };
const summary = { id:"a/b", version:4, requirement:{project:"test"}, quota,
  selected_count:5, approved_count:4, manifest_id:"m1" };

test("overview distinguishes demo, empty local inventory and unavailable legacy service", async t => {
  const state = useRequirements();
  let demo = true;
  let items = [summary];
  t.mock.method(globalThis, "fetch", async url => items === null ? new Response("<html>") :
    Response.json(url === "/api/centers/health" ? {ok:true,sandbox:true,demo} : {ok:true,items}));
  await state.load();
  assert.match(state.source.value, /演示数据/);
  assert.equal(state.gap.value, 1);
  demo = false;
  items = [];
  await state.load();
  assert.match(state.source.value, /本地库存/);
  assert.equal(state.error.value, "");
  items = null;
  await state.load();
  assert.match(state.error.value, /未启用/);
  assert.equal(state.busy.value, false);
});

test("filtered selection preserves hidden rows and exposes exclusion reasons", () => {
  const visible = [{id:"r1"}, {id:"r2"}];
  const next = toggleVisible(["sim","r1"], visible, true);
  assert.deepEqual(next, ["sim","r1","r2"]);
  assert.deepEqual(toggleVisible(next,visible,false), ["sim"]);
  const row = {selected:true,eligible:true,readable:true,reason:"duplicate_image"};
  assert.equal(exclusion(row), "重复图片");
  assert.equal(exclusion({...row,eligible:false}), "质量未达标");
  assert.equal(exclusion({...row,readable:false}), "不可读");
});

test("create, select, review, freeze and withdraw use latest version and exact payloads", async t => {
  const base = "/api/centers/requirements";
  let version = 0;
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    calls.push([url,options.method,JSON.parse(options.body)]);
    return Response.json({...summary,ok:true,version:++version,items:[],manifests:[]});
  });
  let d = await detail("", undefined, summary.requirement);
  assert.deepEqual(calls.pop(), [base,"POST",{requirement:summary.requirement}]);
  const review = {action:"review",ids:["r1"],reviewer:"复核人",note:"核对"};
  for (const {action,...fields} of [{action:"select",ids:["r1"]},{...review,decision:"approved"},
    {action:"freeze"},{...review,decision:"withdrawn"},{action:"select",ids:[]}]) {
    const payload = {...fields,version:d.version};
    d = await detail(d.id, {action,...payload});
    assert.deepEqual(calls.pop(), [base+"/a%2Fb/"+action,"POST",payload]);
    assert.equal(d.version,payload.version+1);
  }
});

test("conflicts never retry and history requires a matching internal manifest", async t => {
  const responses = [Response.json({error:"过期"},{status:409}),
    ...[{}, {training_eligible:true}, {training_eligible:false,manifest_id:"other"}, {training_eligible:false}]
      .map(extra => Response.json({ok:true,manifest_id:"m1",items:[],...extra}))];
  const mock = t.mock.method(globalThis,"fetch",async () => responses.shift());
  await assert.rejects(detail("a",{action:"freeze",version:2}), Conflict);
  assert.equal(mock.mock.callCount(),1);
  for (let i=0; i<3; i++) await assert.rejects(manifest("a","m1"), /取消下载/);
  assert.equal(JSON.parse(await manifest("a","m1")).training_eligible,false);
  assert.equal(mock.mock.calls.at(-1).arguments[0],"/api/centers/requirements/a/manifests/m1");
});
