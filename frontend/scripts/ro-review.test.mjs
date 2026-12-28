import test from "node:test";
import assert from "node:assert/strict";
import {canApprove, evidenceFor, handoff, loadEvidence, pageRows, pageSize, reviewTargets,
  toggleVisible} from "../src/requirements.ts";

const sha = "a".repeat(64);
const row = {id:"ro_"+sha, origin:"real", source_id:"frame_screen", task_id:"0123456789abcdef",
  country:"RO", image_sha256:sha, decision:"approved", eligible:true, readable:true};
const evidence = {width:1920,height:1080,score:0.95,image_sha256:sha,thumb_sha256:"b".repeat(64),
  sim_stem:"frame1",boxes:[{box:[1,2,120,80],score:0.95,usable:true}]};
const snapshot = {summary:{task_id:row.task_id,cut:0.89},items:{[row.id]:evidence}};

test("inventory selection spans pages but review never includes hidden or unsaved rows", () => {
  const rows = Array.from({length:12001},(_,i) => ({id:String(i),selected:i!==1}));
  const first = pageRows(rows,1), last = pageRows(rows,Math.ceil(rows.length/pageSize));
  assert.equal(first.length,pageSize);
  assert.equal(last.length,1);
  const all = toggleVisible(toggleVisible([],last,true),first,true);
  assert.deepEqual(toggleVisible(all,first,false),["12000"]);
  assert.deepEqual(reviewTargets(first,all),first.filter(r => r.selected));
  assert.deepEqual(reviewTargets(last,all),last);
});

test("RO approval requires matching task, digest, bounded boxes and a loaded thumbnail", () => {
  assert.equal(evidenceFor(row,snapshot),evidence);
  assert.equal(canApprove(row,evidence,true),true);
  assert.equal(canApprove(row,evidence,false),false);
  assert.equal(canApprove({...row,eligible:false},evidence,true),false);
  assert.equal(canApprove({...row,id:"real-1",task_id:"demo"},undefined,false),true);
  assert.equal(evidenceFor({...row,task_id:"different"},snapshot),undefined);
  for (const change of [{image_sha256:"wrong"},{thumb_sha256:null},{width:100},{boxes:[]}]) {
    const e = evidenceFor(row,{...snapshot,items:{[row.id]:{...evidence,...change}}});
    assert.equal(canApprove(row,e,true),false);
  }
});

test("absent evidence fails closed and uses only a read request",async t => {
  t.mock.method(globalThis,"fetch",async (url,options) => {
    assert.equal(url,"/api/centers/ro-evidence");
    assert.equal(options.body,undefined);
    return Response.json({ok:true,summary:null,items:{}});
  });
  await assert.rejects(loadEvidence(),/缺少/);
});

test("simulation export intersects approved frozen rows with usable evidence and deduplicates", () => {
  const json = items => JSON.stringify({items,manifest_id:"m",training_eligible:false,requirement:{country:"RO"}});
  assert.deepEqual(handoff(json([row,row]),snapshot),{task:"0123456789",country:"RO",manifest_id:"m",stems:["frame1"]});
  for (const change of [{decision:"pending"},{decision:"withdrawn"},{readable:false},{country:"DE"},{id:"other"}])
    assert.throws(() => handoff(json([{...row,...change}]),snapshot),/暂无/);
  const blocked = structuredClone(snapshot);
  blocked.items[row.id].boxes[0].usable = false;
  assert.throws(() => handoff(json([row]),blocked),/暂无/);
});
