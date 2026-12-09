// check.py 用 node 跑的，不用自己執行
// 改 bytes 格式或 constants 的話 check.py 也要改
"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
var crypto = require("crypto");

var config = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));

// 假裝是瀏覽器，順序照 index.html
var box = { console: console, atob: atob };
vm.createContext(box);

function load(file) {
  var code = fs.readFileSync(file, "utf8");
  vm.runInContext(code, box, { filename: file });
}

var webDir = config.web_dir;
load(path.join(webDir, "js", "rules.js"));
load(path.join(webDir, "js", "core.js"));
load(path.join(webDir, "js", "agent.js"));

var S = box.Shmup;
var F = S.Features;
var M = S.SimForCheck;

function float64Bytes(numbers) {
  var buf = Buffer.alloc(numbers.length * 8);
  for (var i = 0; i < numbers.length; i++) {
    buf.writeDoubleLE(numbers[i], i * 8);
  }
  return buf;
}

function float32Bytes(numbers) {
  var f32 = new Float32Array(numbers);
  var buf = Buffer.alloc(f32.length * 4);
  for (var i = 0; i < f32.length; i++) {
    buf.writeFloatLE(f32[i], i * 4);
  }
  return buf;
}

function sha256(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function boolNumber(b) {
  if (b) {
    return 1;
  }
  return 0;
}

function partOne(world, obs) {
  var numbers = [boolNumber(world.done), world.stage, world.score, world.player.hp,
                 boolNumber(world.cleared), world.frame, world.graze];
  return Buffer.concat([float32Bytes(obs), float64Bytes(numbers)]);
}

function stateVector(world) {
  var v = [];
  var p = world.player;
  var d = world.director;
  var i;
  v.push(world.rng.state, world.stage, world.stageFrame, world.score, world.cancelScore,
         boolNumber(world.done),
         boolNumber(world.cleared), d.state, d.waveTimer, d.warnTimer, boolNumber(d.lateDone));
  v.push(p.x, p.y, p.hp, p.bombs, p.power, boolNumber(p.shield), p.invuln, p.fireCooldown, p.powerTimer);
  v.push(world.enemies.length, world.bullets.length, world.shots.length, world.items.length);
  for (i = 0; i < world.enemies.length; i++) {
    var e = world.enemies[i];
    v.push(config.enemy_kinds.indexOf(e.kind), e.x, e.y, e.vx, e.vy, e.hp, e.maxHp, e.radius, e.score,
           e.drop, e.age, boolNumber(e.alive), e.state, e.timer, e.fireTimer, e.altTimer, e.homeX, e.amp,
           e.phase, e.targetY, boolNumber(e.isBoss), e.phaseIndex, e.phaseTimer, boolNumber(e.rage));
  }
  for (i = 0; i < world.bullets.length; i++) {
    var b = world.bullets[i];
    v.push(b.x, b.y, b.vx, b.vy, b.r, boolNumber(b.grazed), boolNumber(b.alive));
  }
  for (i = 0; i < world.shots.length; i++) {
    var s = world.shots[i];
    v.push(s.x, s.y, s.vx, s.vy, boolNumber(s.alive));
  }
  for (i = 0; i < world.items.length; i++) {
    var it = world.items[i];
    v.push(it.x, it.y, it.vy, it.kind, boolNumber(it.magnet), boolNumber(it.alive));
  }
  return float64Bytes(v);
}

function valueBytes(value, parts) {
  if (value === null) {
    parts.push(Buffer.from("n"));
  } else if (value === true) {
    parts.push(Buffer.from("t"));
  } else if (value === false) {
    parts.push(Buffer.from("f"));
  } else if (typeof value === "number") {
    parts.push(Buffer.from("d"));
    parts.push(float64Bytes([value]));
  } else if (typeof value === "string") {
    var text = Buffer.from(value, "utf8");
    var len = Buffer.alloc(4);
    len.writeUInt32LE(text.length, 0);
    parts.push(Buffer.from("s"), len, text);
  } else if (Array.isArray(value)) {
    var count = Buffer.alloc(4);
    count.writeUInt32LE(value.length, 0);
    parts.push(Buffer.from("l"), count);
    for (var i = 0; i < value.length; i++) {
      valueBytes(value[i], parts);
    }
  } else {
    throw new Error("check_js.js does not know this event value: " + value);
  }
}

function eventBytes(events) {
  var parts = [];
  for (var i = 0; i < events.length; i++) {
    var ev = events[i];
    parts.push(Buffer.from(ev[0], "utf8"), Buffer.from([0]), float64Bytes([ev[1], ev[2]]));
    valueBytes(ev[3], parts);
  }
  return Buffer.concat(parts);
}

var policies = [];
var modelReport = {};
for (var mi = 0; mi < config.models.length; mi++) {
  var entry = config.models[mi];
  var report = { loaded: false, reason: "" };
  modelReport[entry.id] = report;
  if (!fs.existsSync(entry.file)) {
    report.reason = "the web model file " + entry.file + " was not found";
    continue;
  }
  load(entry.file);
  var data = S.MODELS_DATA ? S.MODELS_DATA[entry.id] : null;
  if (!data) {
    report.reason = entry.file + " does not define the model " + entry.id;
    continue;
  }
  if (data.obs_dim !== F.OBS_DIM || data.n_actions !== F.ACTIONS.length) {
    report.reason = "the web model has " + data.obs_dim + " inputs and " + data.n_actions +
                    " actions, the game has " + F.OBS_DIM + " and " + F.ACTIONS.length +
                    " (export it again)";
    continue;
  }
  // 拿不到 Policy，只能繞一圈用 loadModel，這裡會馬上 callback
  var got = null;
  S.loadModel({ id: entry.id }, function (p) {
    got = p;
  });
  if (got === null) {
    report.reason = "agent.js refused the model";
    continue;
  }
  report.loaded = true;
  policies.push({ id: entry.id, policy: got });
}

function playRun(run) {
  var total = crypto.createHash("sha256");
  var each = [];
  var logits = {};
  var k;
  for (k = 0; k < policies.length; k++) {
    logits[policies[k].id] = [];
  }
  var obs = new Float64Array(F.OBS_DIM);
  var obsHashes = [];
  var log = [];
  var world = new S.World(run.seed);
  var originalEmit = S.World.prototype.emit;
  world.emit = function (name, x, y, value) {
    if (value === undefined) {
      value = null;
    }
    log.push([name, x, y, value]);
    originalEmit.call(this, name, x, y, value);
  };
  var t = 0;
  F.observe(world, obs);
  total.update(float32Bytes(obs));
  total.update(stateVector(world));
  for (var step = 0; step < run.actions.length; step++) {
    if (run.policy_every > 0 && step % run.policy_every === 0) {
      // check.py 只拿 hash 對得上的 observation 比 AI
      obsHashes.push(sha256(float32Bytes(obs)).slice(0, 16));
      for (k = 0; k < policies.length; k++) {
        logits[policies[k].id].push(Array.from(policies[k].policy.logits(obs)));
      }
    }
    if (run.check_hp !== null) {
      world.player.hp = run.check_hp;
    }
    var move = F.ACTIONS[run.actions[step]];
    log = [];
    for (var frame = 0; frame < config.frame_skip; frame++) {
      world.step(move[0], move[1], move[2] === 1 && frame === 0);
      if (world.done) {
        break;
      }
    }
    t += 1;
    F.observe(world, obs);
    var one = partOne(world, obs);
    var two = stateVector(world);
    var three = eventBytes(log);
    total.update(one);
    total.update(two);
    total.update(three);
    each.push(sha256(one).slice(0, 16) + sha256(two).slice(0, 16) + sha256(three).slice(0, 16));
    if (world.done || t >= run.max_steps) {
      world.reset(run.seed + 1 + step);
      t = 0;
      F.observe(world, obs);
      total.update(float32Bytes(obs));
      total.update(stateVector(world));
    }
  }
  return { digest: total.digest("hex"), each: each, logits: logits, obs_hashes: obsHashes };
}

function mathDigests() {
  var a = config.math.a;
  var b = config.math.b;
  var sin = [];
  var cos = [];
  var atan2 = [];
  for (var i = 0; i < a.length; i++) {
    sin.push(M.sin(a[i]));
    cos.push(M.cos(a[i]));
    atan2.push(M.atan2(a[i], b[i]));
  }
  return { sin: sha256(float64Bytes(sin)), cos: sha256(float64Bytes(cos)), atan2: sha256(float64Bytes(atan2)) };
}

var constants = {
  ACTIONS: F.ACTIONS, OBS_DIM: F.OBS_DIM, N_BULLETS: F.N_BULLETS, N_ENEMIES: F.N_ENEMIES,
  N_ITEMS: F.N_ITEMS, N_BOSSES: F.N_BOSSES, GRID: F.GRID, CELL: F.CELL, LOOKAHEAD: F.LOOKAHEAD,
  POS_X: F.POS_X, POS_Y: F.POS_Y, VEL: F.VEL, OFF_BULLETS: F.OFF_BULLETS, OFF_ENEMIES: F.OFF_ENEMIES,
  OFF_GRID: F.OFF_GRID, OFF_ITEMS: F.OFF_ITEMS, OFF_BOSS: F.OFF_BOSS, OFF_POWER_TIMER: F.OFF_POWER_TIMER,
  PI: M.PI, HALF_PI: M.HALF_PI, QUARTER_PI: M.QUARTER_PI, TAN_PI_8: M.TAN_PI_8, TAU: M.TAU,
  SIN_COEFFS: M.SIN_COEFFS, COS_COEFFS: M.COS_COEFFS, ATAN_COEFFS: M.ATAN_COEFFS,
  ENTRY_Y: M.ENTRY_Y, SPLITS: M.SPLITS
};

var runs = [];
for (var ri = 0; ri < config.runs.length; ri++) {
  runs.push(playRun(config.runs[ri]));
}
var result = { constants: constants, math: mathDigests(), models: modelReport, runs: runs };
process.stdout.write(JSON.stringify(result) + "\n");
