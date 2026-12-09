(function (S) {
  "use strict";
  var R = S.RULES;

  // 照 training/observation.py 寫的，改的話 C++ 也要改

  // [dx, dy, bomb]，炸彈只按決策的第一個 frame
  var ACTIONS = [[0, 0, 0], [-1, 0, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0],
                 [-1, -1, 0], [1, -1, 0], [-1, 1, 0], [1, 1, 0], [0, 0, 1]];

  var N_BULLETS = 48;
  var N_ENEMIES = 8;
  var N_ITEMS = 2;
  var N_BOSSES = 2;
  var GRID = 9;
  var CELL = 28.0;
  // [往後幾個 frame, 權重]
  var LOOKAHEAD = [[0, 1.0], [6, 0.75], [12, 0.5], [18, 0.25]];
  var POS_X = 240.0;
  var POS_Y = 360.0;
  var VEL = 6.0;
  var OFF_BULLETS = 7;
  var OFF_ENEMIES = OFF_BULLETS + N_BULLETS * 5;
  var OFF_GRID = OFF_ENEMIES + N_ENEMIES * 8;
  var OFF_ITEMS = OFF_GRID + GRID * GRID;
  var OFF_BOSS = OFF_ITEMS + N_ITEMS * 4;
  var OFF_POWER_TIMER = OFF_BOSS + N_BOSSES * 5;
  var OBS_DIM = OFF_POWER_TIMER + 1;

  // a、b 是 [距離平方, index, 東西]，同距離比 index，跟 Python 一樣
  function compareByDistance(a, b) {
    if (a[0] < b[0]) {
      return -1;
    }
    if (a[0] > b[0]) {
      return 1;
    }
    return a[1] - b[1];
  }

  function nearest(things, px, py, k) {
    var scored = [];
    for (var i = 0; i < things.length; i++) {
      var t = things[i];
      if (!t.alive) {
        continue;
      }
      var dx = t.x - px;
      var dy = t.y - py;
      scored.push([dx * dx + dy * dy, i, t]);
    }
    scored.sort(compareByDistance);
    var result = [];
    for (var j = 0; j < scored.length && j < k; j++) {
      result.push(scored[j][2]);
    }
    return result;
  }

  function mark(o, gx, gy, weight) {
    if (gx >= 0 && gx < GRID && gy >= 0 && gy < GRID) {
      var k = OFF_GRID + gy * GRID + gx;
      if (weight > o[k]) {
        o[k] = weight;
      }
    }
  }

  function dangerGrid(world, px, py, o) {
    var half = GRID / 2.0;
    for (var i = 0; i < world.bullets.length; i++) {
      var b = world.bullets[i];
      if (!b.alive) {
        continue;
      }
      for (var j = 0; j < LOOKAHEAD.length; j++) {
        var t = LOOKAHEAD[j][0];
        var gx = Math.floor((b.x + b.vx * t - px) / CELL + half);
        var gy = Math.floor((b.y + b.vy * t - py) / CELL + half);
        mark(o, gx, gy, LOOKAHEAD[j][1]);
      }
    }
    for (var n = 0; n < world.enemies.length; n++) {
      var e = world.enemies[n];
      if (!e.alive) {
        continue;
      }
      var r = e.radius * R.ENEMY_CONTACT_SCALE;
      var x0 = Math.floor((e.x - r - px) / CELL + half);
      var x1 = Math.floor((e.x + r - px) / CELL + half);
      var y0 = Math.floor((e.y - r - py) / CELL + half);
      var y1 = Math.floor((e.y + r - py) / CELL + half);
      if (x1 < 0 || y1 < 0 || x0 >= GRID || y0 >= GRID) {
        continue;
      }
      for (var cy = Math.max(y0, 0); cy <= Math.min(y1, GRID - 1); cy++) {
        for (var cx = Math.max(x0, 0); cx <= Math.min(x1, GRID - 1); cx++) {
          mark(o, cx, cy, 1.0);
        }
      }
    }
  }

  // out 重複用，會先清 0
  function observe(world, out) {
    var o = out;
    var i;
    for (i = 0; i < o.length; i++) {
      o[i] = 0;
    }
    var p = world.player;
    var px = p.x;
    var py = p.y;

    o[0] = px / R.WIDTH * 2 - 1;
    o[1] = py / R.HEIGHT * 2 - 1;
    o[2] = p.hp / R.PLAYER_MAX_HP;
    o[3] = p.bombs / R.PLAYER_MAX_BOMBS;
    o[4] = (p.power - 1) / (R.PLAYER_MAX_POWER - 1);
    if (p.shield) {
      o[5] = 1.0;
    } else {
      o[5] = 0.0;
    }
    o[6] = p.invuln / R.INVULN_FRAMES;

    var j = OFF_BULLETS;
    var bullets = nearest(world.bullets, px, py, N_BULLETS);
    for (i = 0; i < bullets.length; i++) {
      var b = bullets[i];
      o[j] = (b.x - px) / POS_X;
      o[j + 1] = (b.y - py) / POS_Y;
      o[j + 2] = b.vx / VEL;
      o[j + 3] = b.vy / VEL;
      o[j + 4] = b.r / 10.0;
      j += 5;
    }

    j = OFF_ENEMIES;
    var enemies = nearest(world.enemies, px, py, N_ENEMIES);
    for (i = 0; i < enemies.length; i++) {
      var e = enemies[i];
      o[j] = (e.x - px) / POS_X;
      o[j + 1] = (e.y - py) / POS_Y;
      o[j + 2] = e.vx / VEL;
      o[j + 3] = e.vy / VEL;
      o[j + 4] = e.radius / 50.0;
      o[j + 5] = e.hp / e.maxHp;
      if (e.isBoss) {
        o[j + 6] = 1.0;
      } else {
        o[j + 6] = 0.0;
      }
      o[j + 7] = 1.0;
      j += 8;
    }

    dangerGrid(world, px, py, o);

    j = OFF_ITEMS;
    var items = nearest(world.items, px, py, N_ITEMS);
    for (i = 0; i < items.length; i++) {
      var it = items[i];
      o[j] = (it.x - px) / POS_X;
      o[j + 1] = (it.y - py) / POS_Y;
      o[j + 2] = it.kind / 4.0;
      o[j + 3] = 1.0;
      j += 4;
    }

    j = OFF_BOSS;                                // 照出生順序
    var count = 0;
    for (i = 0; i < world.enemies.length && count < N_BOSSES; i++) {
      var m = world.enemies[i];
      if (!m.isBoss || !m.alive) {
        continue;
      }
      o[j] = 1.0;
      o[j + 1] = (m.x - px) / POS_X;
      o[j + 2] = (m.y - py) / POS_Y;
      o[j + 3] = m.hp / m.maxHp;
      if (m.rage) {
        o[j + 4] = 1.0;
      } else {
        o[j + 4] = 0.0;
      }
      j += 5;
      count += 1;
    }

    if (p.power > 1) {
      o[OFF_POWER_TIMER] = p.powerTimer / R.POWER_DECAY_FRAMES;
    }
    return o;
  }

  S.Features = {
    ACTIONS: ACTIONS,
    OBS_DIM: OBS_DIM,
    observe: observe,
    // 下面只給 check-sim 比對用
    N_BULLETS: N_BULLETS, N_ENEMIES: N_ENEMIES, N_ITEMS: N_ITEMS, N_BOSSES: N_BOSSES,
    GRID: GRID, CELL: CELL, LOOKAHEAD: LOOKAHEAD, POS_X: POS_X, POS_Y: POS_Y, VEL: VEL,
    OFF_BULLETS: OFF_BULLETS, OFF_ENEMIES: OFF_ENEMIES, OFF_GRID: OFF_GRID, OFF_ITEMS: OFF_ITEMS,
    OFF_BOSS: OFF_BOSS, OFF_POWER_TIMER: OFF_POWER_TIMER
  };

  // 權重用 python -m training export 匯出

  // little-endian float32
  function decode(b64) {
    var text = atob(b64);
    var bytes = new Uint8Array(text.length);
    for (var i = 0; i < text.length; i++) {
      bytes[i] = text.charCodeAt(i);
    }
    return new Float32Array(bytes.buffer);
  }

  class Linear {
    constructor(spec) {
      this.nIn = spec["in"];
      this.nOut = spec.out;
      this.w = decode(spec.w);                         // [out][in]，row-major
      this.b = decode(spec.b);
      this.act = spec.act;                             // tanh、relu 或 none
    }

    forward(x) {
      var y = new Float32Array(this.nOut);
      var n = this.nIn;
      for (var o = 0; o < this.nOut; o++) {
        var s = this.b[o];
        var base = o * n;
        for (var i = 0; i < n; i++) {
          s += this.w[base + i] * x[i];
        }
        if (this.act === "tanh") {
          s = Math.tanh(s);
        } else if (this.act === "relu" && s < 0) {
          s = 0;
        }
        y[o] = s;
      }
      return y;
    }
  }

  class Policy {
    constructor(model) {
      this.layers = [];
      for (var i = 0; i < model.layers.length; i++) {
        this.layers.push(new Linear(model.layers[i]));
      }
    }

    logits(obs) {
      // 訓練時是 float32，不轉的話選的 action 可能跟 Python 不同
      var x = new Float32Array(obs);
      for (var i = 0; i < this.layers.length; i++) {
        x = this.layers[i].forward(x);
      }
      return x;
    }

    sample(obs) {
      var z = this.logits(obs);
      var max = -Infinity;
      for (var i = 0; i < z.length; i++) {
        if (z[i] > max) {
          max = z[i];
        }
      }
      // 先減最大值，exp 才不會爆
      var expz = new Float64Array(z.length);
      var total = 0;
      for (i = 0; i < z.length; i++) {
        expz[i] = Math.exp(z[i] - max);
        total += expz[i];
      }
      var r = Math.random() * total;
      for (i = 0; i < z.length; i++) {
        r -= expz[i];
        if (r < 0) {
          return i;
        }
      }
      return z.length - 1;
    }
  }

  function policyFromData(data) {
    if (!data) {
      return null;
    }
    if (data.obs_dim !== OBS_DIM) {
      console.warn("The model expects", data.obs_dim, "inputs, but the game gives", OBS_DIM,
                   "- it was trained for an older version of the game. Retrain it, then export it again.");
      return null;
    }
    var nActions = ACTIONS.length;
    if (data.n_actions !== nActions) {
      console.warn("The model has", data.n_actions, "actions, but the game has", nActions,
                   "- it was trained for an older version of the game. Retrain it, then export it again.");
      return null;
    }
    return new Policy(data);
  }

  function loadModel(entry, done) {
    if (!S.MODELS_DATA) {
      S.MODELS_DATA = {};
    }
    if (S.MODELS_DATA[entry.id]) {
      done(policyFromData(S.MODELS_DATA[entry.id]), entry);
      return;
    }
    var tag = document.createElement("script");
    tag.src = "model/" + entry.file;
    tag.onload = function () {
      done(policyFromData(S.MODELS_DATA[entry.id]), entry);
    };
    tag.onerror = function () {
      done(null, entry);
    };
    document.head.appendChild(tag);
  }

  S.loadModel = loadModel;
})(this.Shmup = this.Shmup || {});
