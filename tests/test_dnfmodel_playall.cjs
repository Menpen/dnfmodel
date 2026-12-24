"use strict";
// node --test tests/test_dnfmodel_playall.cjs
// Exercise the actual review page with an in-memory canvas, atlases and clock.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const test = require("node:test");
const source = fs.readFileSync(path.join(__dirname, "../scripts/workbench/static/app.js"), "utf8");

function page() {
  class Element {
    children = []; handlers = {}; dataset = {}; style = {}; value = ""; clientWidth = 612;
    classList = {add() {}, remove() {}, toggle() {}};
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this.children = children; }
    addEventListener(name, cb) { this.handlers[name] = cb; }
    click() { this.handlers.click(); }
    setAttribute(name, val) { this[name] = val; }
    querySelector() { return null; }
    querySelectorAll() { return this.children.map(fig => fig.children[1]); }
    scrollIntoView() {}
    getContext() { return {fillRect() {}, drawImage: (...args) => { this.last = args; }}; }
  }
  const elements = new Map();
  function get(id) {
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  }
  const env = {
    document: {getElementById: get, createElement: () => new Element(), addEventListener() {}, body: new Element()},
    window: {innerHeight: 930, addEventListener() {}},
    location: {hash: ""}, history: {replaceState() {}}, URLSearchParams,
    Image: class {complete = true; naturalWidth = 100;},
    setTimeout(fn, ms) { env.wait = ms; env.next = fn; },
    clearTimeout() { env.next = null; },
  };
  vm.createContext(env);
  vm.runInContext(source.slice(0, source.lastIndexOf("loadProjects().catch")) + "\nObject.assign(this, {state: S, unit, asset});", env);
  const unit = (id, frames, box) => ({
    id, frames, box, label: id, review: {status: ""}, meta: frames.map(i => i === 1 ? {delay_ms: 250} : {}),
    atlas: {cw: box[2] - box[0], ch: box[3] - box[1], cols: 2}
  });
  const a = {kind: "character", id: "character", weapon: "拳套", frame_count: 4,
    units: [unit("B", [1], [25, 40, 100, 130]), unit("A", [0, 2], [10, 10, 70, 100]), unit("C", [3], [20, 30, 110, 140])]};
  Object.assign(env.state, {asset: a.id, data: {assets: [a], issues: [], units: {}}, mode: "pro"});
  get("weapon").checked = true;
  env.selectUnit("B");
  return {env, get, a, unit, slot: () => env.unit().frames[env.state.k], pair: () => get("stage").querySelectorAll()};
}

test("all slots, fixed origin, full last delay, no auto-wrap", () => {
  const {env, get, slot, pair} = page();
  get("playAll").click();
  const [left, right] = pair();
  for (const [i, delay, dest] of [[0,100,[0,0]], [1,250,[45,90]], [2,100,[0,0]], [3,100,[30,60]]]) {
    assert.equal(slot(), i);
    assert.equal(env.wait, delay);
    assert.equal(pair()[0], left);
    assert.equal(pair()[1], right);
    assert.deepEqual(left.last.slice(5), right.last.slice(5));
    assert.deepEqual(left.last.slice(5,7), dest);
    assert.equal(left.last[1], i === 2 ? 60 : 0);
    env.next();
  }
  assert.equal(env.next, null);
  assert.equal(slot(), 3);
  assert.match(get("allProgress").textContent, /4\/4.*0.55 秒/);
  get("play").click();
  assert.equal(slot(), 0);
});

test("late atlas, paused stepping, equipment, drafts and single-group playback", () => {
  const {env, get, slot, pair} = page();
  get("playAll").click();
  const img = env.sheet("new", env.asset().units[0]);
  img.complete = false;
  env.next();
  assert.equal(slot(), 0);
  img.complete = true;
  env.next();
  assert.equal(slot(), 1);
  env.toggleDraftFrame();
  get("draftNote").value = "test";
  get("next").click();
  assert.equal(env.next, null);
  assert.equal(slot(), 2);
  assert.equal(get("draftNote").value, "");
  assert.equal(env.state.draft.frames.length, 0);
  get("weapon").checked = false;
  get("weapon").handlers.change();
  get("prev").click();
  assert.equal(get("draftNote").value, "test");
  assert.equal(env.state.draft.frames[0], 1);
  for (const canvas of pair()) assert.match(canvas.last[0].src, /weapon=0/);
  get("playAll").click();
  get("next").click();
  assert.equal(env.state.sequence, null);
  assert.equal(slot(), 1);
});

test("seeking while playing or paused keeps the requested position", () => {
  const {env, get, slot} = page();
  get("playAll").click();
  const slider = get("seekAll");
  for (const n of [4, 2, 1]) {
    slider.value = String(n);
    slider.handlers.input();
    assert.equal(slot(), n - 1);
    assert.equal(env.next, null);
  }
});

test("missing tail, gap, duplicate and out-of-range slot are never shown as complete", () => {
  const {env, a} = page();
  a.frame_count++;
  assert.match(env.sequenceFor(a).error, /第 5 帧/);
  a.frame_count--;
  a.units[0].frames = [];
  assert.match(env.sequenceFor(a).error, /第 2 帧/);
  for (const slot of [0, 4]) {
    a.units[0].frames = [slot];
    assert.match(env.sequenceFor(a).error, /重复或越界/);
  }
});

function pilotPage() {
  const result = page(), {env, a, unit} = result;
  a.frame_count = 23;
  a.units = [unit("B", [1], [25, 40, 100, 130]), unit("A", [7, 9], [10, 10, 70, 100]),
             unit("C", [20], [20, 30, 110, 140]), unit("D", [5], [30, 10, 70, 100]),
             unit("other", [8], [0, 0, 500, 500])];
  env.state.data.pilot = {four_required: true, groups: [
    {id: "idle", label: "休闲待机", action: "A", slots: [7, 9]},
    {id: "battle_idle", label: "战斗待机", action: "B", slots: [1]},
    {id: "walk", label: "走路", action: "C", slots: [20]},
    {id: "run", label: "奔跑", action: "D", slots: [5]},
  ]};
  return result;
}

test("four pilot groups use class slots, one world origin and an independent timeline", () => {
  const {env, get, slot, pair} = pilotPage();
  get("playPilot").click();
  const [left, right] = pair();
  assert.deepEqual(Array.from(env.state.sequence.box), [10, 10, 110, 140]);
  assert.equal(get("seekAll").max, 5);
  for (const [n, i] of [7, 9, 1, 20, 5].entries()) {
    assert.equal(slot(), i);
    assert.equal(get("seekAll").value, n + 1);
    assert.equal(env.wait, i === 1 ? 250 : 100);
    assert.equal(pair()[0], left);
    assert.equal(pair()[1], right);
    assert.deepEqual(left.last.slice(5), right.last.slice(5));
    assert.equal(get("pilotGroups").children[Math.max(n - 1, 0)]["aria-current"], "true");
    env.next();
  }
  assert.equal(env.next, null);
  assert.match(get("allProgress").textContent, /5\/5.*0\.65 秒/);
  get("play").click();
  assert.equal(slot(), 7);
  get("pilotGroups").children[2].click();
  assert.equal(slot(), 20);
  assert.equal(env.next, null);
  get("prev").click();
  assert.equal(slot(), 1);
  get("next").click();
  assert.equal(slot(), 20);
  get("seekAll").value = 2;
  get("seekAll").handlers.input();
  assert.equal(slot(), 9);
  get("playPilot").click();
  assert.equal(slot(), 9);
  assert.equal(env.state.sequence, null);
});

test("joined pilot clips follow the recorded order and still address the right atlas cells", () => {
  const {env, get, slot, pair} = pilotPage();
  env.state.data.pilot.groups[0].slots.reverse();
  get("playPilot").click();
  assert.equal(slot(), 9);
  assert.equal(pair()[0].last[1], 60);
  env.next();
  assert.equal(slot(), 7);
  assert.equal(pair()[0].last[1], 0);
});

test("gray body stays independent of weapon and scene repro, with explicit failure", () => {
  const {env, get, pair, slot} = pilotPage();
  get("playPilot").click();
  get("bodyOnly").checked = true;
  get("bodyOnly").handlers.change();
  assert.match(pair()[0].last[0].src, /side=mannequin&weapon=0/);
  assert.match(pair()[1].last[0].src, /side=new&weapon=1/);
  const context = env.sceneContext();
  assert.equal(context.layers.mannequin, true);
  assert.equal(env.sceneQuery({context}).get("ref"), "mannequin");
  const img = env.sheet("native");
  img.naturalWidth = 0;
  img.onerror();
  assert.equal(get("referenceError").hidden, false);
  env.setPlaying(true);
  assert.equal(env.next, null);
  get("bodyOnly").checked = false;
  get("bodyOnly").handlers.change();
  assert.equal(get("referenceError").hidden, true);
  assert.match(pair()[0].last[0].src, /side=native&weapon=1/);
  assert.equal(slot(), 7);
});

test("incomplete pilot never claims a full run, reviewed status is distinct from approval", () => {
  const {env, get, a} = pilotPage();
  const p = env.state.data.pilot;
  const u = a.units.splice(2, 1)[0];
  get("playPilot").click();
  assert.match(get("sceneNote").textContent, /走路.*缺帧/);
  assert.equal(env.state.sequence, null);
  a.units.push(u);
  p.reviewed = true;
  get("playPilot").click();
  assert.match(get("pilotStatus").textContent, /已审片，待确认/);
  p.approved = true;
  env.next();
  assert.match(get("pilotStatus").textContent, /已确认/);
  get("playAll").click();
  assert.match(get("sceneNote").textContent, /全动作连播/);
  assert.equal(env.state.sequence.mode, "pilot");
});
