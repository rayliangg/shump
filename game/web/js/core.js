// game/sim/py/ 的 JS 版，改這裡的話 Python 和 C++ 也要改
// 抽亂數跟加法的順序別動，改完跑 check-sim
// file:// 不能用 ES module，所以包一層 function
(function (S) {
  "use strict";
  var R = S.RULES;

  class Rng {
    constructor(seed) {
      this.seed(seed);
    }

    seed(seed) {
      var s = (Math.imul(seed >>> 0, 2654435761 | 0) + 0x9E3779B9) >>> 0;
      if (s === 0) {
        s = 0x6D2B79F5;
      }
      this.state = s;
    }

    nextU32() {
      var x = this.state;
      x = (x ^ (x << 13)) >>> 0;
      x = (x ^ (x >>> 17)) >>> 0;
      x = (x ^ (x << 5)) >>> 0;
      this.state = x;
      return x;
    }

    random() {
      return this.nextU32() / 4294967296;
    }

    uniform(a, b) {
      return a + (b - a) * this.random();
    }

    randint(a, b) {
      return a + Math.floor(this.random() * (b - a + 1));
    }

    chance(p) {
      return this.random() < p;
    }

    weighted(pairs) {
      var total = 0;
      for (var i = 0; i < pairs.length; i++) {
        total += pairs[i][1];
      }
      var r = this.random() * total;
      for (var j = 0; j < pairs.length; j++) {
        r -= pairs[j][1];
        if (r < 0) {
          return pairs[j][0];
        }
      }
      return pairs[pairs.length - 1][0];
    }
  }

  // 不能用 Math.sin，原因看 exactmath.py
  var PI = 3.141592653589793;
  var HALF_PI = 1.5707963267948966;
  var QUARTER_PI = 0.7853981633974483;
  var TAN_PI_8 = 0.41421356237309503;
  var TAU = 2 * Math.PI;

  function factorial(n) {
    var f = 1;
    for (var i = 2; i <= n; i++) {
      f *= i;
    }
    return f;
  }

  function sign(n) {
    if (n % 2 === 1) {
      return -1;
    }
    return 1;
  }

  // Taylor 係數，高次在前
  var SIN_COEFFS = [];
  var COS_COEFFS = [];
  var ATAN_COEFFS = [];
  for (var n = 7; n >= 0; n--) {
    SIN_COEFFS.push(sign(n) / factorial(2 * n + 1));
  }
  for (var n2 = 8; n2 >= 0; n2--) {
    COS_COEFFS.push(sign(n2) / factorial(2 * n2));
  }
  for (var n3 = 20; n3 >= 0; n3--) {
    ATAN_COEFFS.push(sign(n3) / (2 * n3 + 1));
  }

  function horner(coeffs, x2) {
    var acc = 0;
    for (var i = 0; i < coeffs.length; i++) {
      acc = acc * x2 + coeffs[i];
    }
    return acc;
  }

  // JS 的 -1 % 4 是 -1，Python 是 3
  function mod4(k) {
    return ((k % 4) + 4) % 4;
  }

  function exactSin(x) {
    var k = Math.floor(x / HALF_PI + 0.5);
    var r = x - k * HALF_PI;
    var r2 = r * r;
    var q = mod4(k);
    if (q === 0) {
      return r * horner(SIN_COEFFS, r2);
    } else if (q === 1) {
      return horner(COS_COEFFS, r2);
    } else if (q === 2) {
      return -(r * horner(SIN_COEFFS, r2));
    } else {
      return -horner(COS_COEFFS, r2);
    }
  }

  function exactCos(x) {
    var k = Math.floor(x / HALF_PI + 0.5);
    var r = x - k * HALF_PI;
    var r2 = r * r;
    var q = mod4(k);
    if (q === 0) {
      return horner(COS_COEFFS, r2);
    } else if (q === 1) {
      return -(r * horner(SIN_COEFFS, r2));
    } else if (q === 2) {
      return -horner(COS_COEFFS, r2);
    } else {
      return r * horner(SIN_COEFFS, r2);
    }
  }

  function atanSmall(u) {
    return u * horner(ATAN_COEFFS, u * u);
  }

  function atanUnit(t) {
    if (t > TAN_PI_8) {
      return QUARTER_PI + atanSmall((t - 1) / (t + 1));
    }
    return atanSmall(t);
  }

  function exactAtan2(y, x) {
    var ax = Math.abs(x);
    var ay = Math.abs(y);
    if (ax === 0 && ay === 0) {
      return 0;
    }
    var a;
    if (ax >= ay) {
      a = atanUnit(ay / ax);
    } else {
      a = HALF_PI - atanUnit(ax / ay);
    }
    if (x < 0) {
      a = PI - a;
    }
    if (y < 0) {
      a = -a;
    }
    return a;
  }

  var ITEM_CHOICES = [];
  for (var itemKind = 0; itemKind < R.ITEM_WEIGHTS.length; itemKind++) {
    ITEM_CHOICES.push([itemKind, R.ITEM_WEIGHTS[itemKind]]);
  }

  function keepAlive(list) {
    var result = [];
    for (var i = 0; i < list.length; i++) {
      if (list[i].alive) {
        result.push(list[i]);
      }
    }
    return result;
  }

  // 跟 Python 的 copy_list 一樣，這輪新加的先不跑
  function copyList(list) {
    var result = [];
    for (var i = 0; i < list.length; i++) {
      result.push(list[i]);
    }
    return result;
  }

  class Player {
    constructor() {
      this.x = R.WIDTH / 2;
      this.y = R.PLAYER_START_Y;
      this.hp = R.PLAYER_MAX_HP;
      this.bombs = R.PLAYER_START_BOMBS;
      this.power = 1;
      this.shield = false;
      this.invuln = 0;
      this.fireCooldown = 0;
      this.moveX = 0;
      this.powerTimer = 0;         // 數到 POWER_DECAY_FRAMES 就掉一級
    }

    move(dx, dy) {
      var speed = R.PLAYER_SPEED;
      if (dx && dy) {
        speed *= R.DIAGONAL;
      }
      this.x = Math.min(Math.max(this.x + dx * speed, R.PLAYER_HALF_W), R.WIDTH - R.PLAYER_HALF_W);
      this.y = Math.min(Math.max(this.y + dy * speed, R.PLAYER_HALF_H), R.HEIGHT - R.PLAYER_HALF_H);
      this.moveX = dx;
    }

    shots() {
      var x = this.x;
      var y = this.y - R.PLAYER_HALF_H;
      var s = R.SHOT_SPEED;
      var p = this.power;
      if (p === 1) {
        return [new Shot(x, y, 0, -s)];
      }
      if (p === 2) {
        return [new Shot(x - 8, y, 0, -s), new Shot(x + 8, y, 0, -s)];
      }
      if (p === 3) {
        return [new Shot(x, y, 0, -s), new Shot(x - 6, y, -1.6, -s), new Shot(x + 6, y, 1.6, -s)];
      }
      return [new Shot(x - 8, y, 0, -s), new Shot(x + 8, y, 0, -s),
              new Shot(x - 10, y, -2.6, -s), new Shot(x + 10, y, 2.6, -s),
              new Shot(x, y - 6, 0, -s)];
    }
  }

  class Shot {
    constructor(x, y, vx, vy) {
      this.x = x;
      this.y = y;
      this.vx = vx;
      this.vy = vy;
      this.alive = true;
    }

    update() {
      this.x += this.vx;
      this.y += this.vy;
      if (this.y < -20 || this.x < -20 || this.x > R.WIDTH + 20) {
        this.alive = false;
      }
    }
  }

  class Bullet {
    constructor(x, y, vx, vy, kind) {
      if (!kind) {
        kind = "orb";
      }
      this.x = x;
      this.y = y;
      this.vx = vx;
      this.vy = vy;
      this.kind = kind;
      this.r = R.BULLET_RADIUS[kind];
      this.grazed = false;
      this.alive = true;
    }

    update() {
      this.x += this.vx;
      this.y += this.vy;
      var m = R.BULLET_MARGIN;
      if (this.x < -m || this.x > R.WIDTH + m || this.y < -m || this.y > R.HEIGHT + m) {
        this.alive = false;
      }
    }
  }

  class Item {
    constructor(x, y, kind) {
      this.x = x;
      this.y = y;
      this.kind = kind;
      this.vy = R.ITEM_POP_SPEED;
      this.magnet = false;
      this.alive = true;
      this.age = 0;
    }

    update(player) {
      this.age += 1;
      var dx = player.x - this.x;
      var dy = player.y - this.y;
      var d2 = dx * dx + dy * dy;
      if (!this.magnet) {
        if (player.y < R.COLLECT_LINE_Y || d2 < R.ITEM_MAGNET_RADIUS * R.ITEM_MAGNET_RADIUS) {
          this.magnet = true;
        }
      }
      if (this.magnet) {
        var d = Math.sqrt(d2);
        if (d > 1e-6) {
          var step = Math.min(R.ITEM_MAGNET_SPEED, d);
          this.x += dx / d * step;
          this.y += dy / d * step;
        }
      } else {
        this.vy = Math.min(this.vy + 0.08, R.ITEM_FALL_SPEED);
        this.y += this.vy;
        if (this.y > R.HEIGHT + 20) {
          this.alive = false;
        }
      }
    }
  }

  function aimAngle(x, y, target) {
    return exactAtan2(target.y - y, target.x - x);
  }

  function single(out, x, y, angle, speed, kind) {
    out.push(new Bullet(x, y, exactCos(angle) * speed, exactSin(angle) * speed, kind));
  }

  function fan(out, x, y, angle, speed, count, spread, kind) {
    var start = angle - spread / 2;
    var step = spread / (count - 1);
    for (var i = 0; i < count; i++) {
      single(out, x, y, start + step * i, speed, kind);
    }
  }

  function ring(out, x, y, count, speed, offset, kind) {
    var step = TAU / count;
    for (var i = 0; i < count; i++) {
      single(out, x, y, offset + step * i, speed, kind);
    }
  }

  class Enemy {
    constructor(kind, x, y, vx, vy, hp) {
      var spec = R.ENEMIES[kind];
      if (hp === undefined) {
        hp = spec.hp;
      }
      this.kind = kind;
      this.x = x;
      this.y = y;
      this.vx = vx;
      this.vy = vy;
      this.hp = hp;
      this.maxHp = hp;
      this.radius = spec.radius;
      this.score = spec.score;
      this.drop = spec.drop;
      this.age = 0;
      this.alive = true;
      this.state = 0;
      this.timer = 0;
      this.fireTimer = 60;
      this.altTimer = 60;
      this.homeX = x;
      this.amp = 0;
      this.phase = 0;
      this.targetY = 0;
      this.flash = 0;
      this.isBoss = (spec.boss === true);
      this.phaseIndex = 0;
      this.phaseTimer = 0;
      this.rage = false;
    }

    damageable() {
      return this.y > 10;
    }

    update(w) {
      this.age += 1;
      if (this.flash) {
        this.flash -= 1;
      }
      var kind = this.kind;
      if (kind === "scout") {
        scout(this, w);
      } else if (kind === "weaver") {
        weaver(this, w);
      } else if (kind === "diver") {
        diver(this, w);
      } else if (kind === "gunship") {
        gunship(this, w);
      } else if (kind === "meteor_big" || kind === "meteor_medium" || kind === "meteor_small") {
        meteor(this);
      } else if (kind === "boss_warden") {
        warden(this, w);
      } else if (kind === "boss_fang") {
        fang(this, w);
      } else if (kind === "boss_dreadnought") {
        dreadnought(this, w);
      }
    }
  }

  // 要跟 enemies.py 的 SPLITS 一樣
  var SPLITS = { meteor_big: "meteor_medium", meteor_medium: "meteor_small" };

  function splitKind(kind) {
    if (SPLITS.hasOwnProperty(kind)) {
      return SPLITS[kind];
    }
    return null;
  }

  function interval(base, d) {
    return Math.max(4, Math.floor(base / d));
  }

  function bossFireRate(w) {
    return R.BOSS_FIRE_RATE[Math.min(w.stage, R.BOSS_FIRE_RATE.length) - 1];
  }

  function offscreen(e) {
    var margin = 60;
    return e.y > R.HEIGHT + margin || e.y < -margin - 40 || e.x < -margin || e.x > R.WIDTH + margin;
  }

  function scout(e, w) {
    e.x += e.vx;
    e.y += e.vy;
    if (e.y > 0) {
      e.fireTimer -= 1;
      if (e.fireTimer <= 0) {
        single(w.bullets, e.x, e.y, aimAngle(e.x, e.y, w.player), 3.0 * w.bulletSpeed());
        e.fireTimer = interval(90, w.fireRate());
      }
    }
    if (e.y > R.HEIGHT + 40) {
      e.alive = false;
    }
  }

  function weaver(e, w) {
    var nx = e.homeX + e.amp * exactSin(e.age * 0.03 + e.phase);
    e.vx = nx - e.x;
    e.x = nx;
    e.y += e.vy;
    if (e.y > 0) {
      e.fireTimer -= 1;
      if (e.fireTimer <= 0) {
        fan(w.bullets, e.x, e.y, HALF_PI, 2.6 * w.bulletSpeed(), 3, 0.5);
        e.fireTimer = interval(110, w.fireRate());
      }
    }
    if (e.y > R.HEIGHT + 40) {
      e.alive = false;
    }
  }

  function diver(e, w) {
    if (e.state === 0) {                  // 進場
      e.y += e.vy;
      if (e.y >= e.targetY) {
        e.state = 1;
        e.timer = 35;
        e.vy = 0;
      }
    } else if (e.state === 1) {           // 鎖定，sprite 會抖
      e.timer -= 1;
      if (e.timer <= 0) {
        var a = aimAngle(e.x, e.y, w.player);
        var speed = 7.5 * w.bulletSpeed();
        e.vx = exactCos(a) * speed;
        e.vy = exactSin(a) * speed;
        e.state = 2;
      }
    } else {                              // 衝刺
      e.x += e.vx;
      e.y += e.vy;
      if (offscreen(e)) {
        e.alive = false;
      }
    }
  }

  function gunship(e, w) {
    if (e.state === 0) {
      e.y += e.vy;
      if (e.y >= e.targetY) {
        e.state = 1;
        e.timer = 300;
        e.vy = 0;
      }
    } else if (e.state === 1) {
      e.vx = exactSin(e.age * 0.02) * 0.8;
      e.x += e.vx;
      e.fireTimer -= 1;
      if (e.fireTimer <= 0) {
        ring(w.bullets, e.x, e.y, 10, 2.2 * w.bulletSpeed(), e.age * 0.05);
        e.fireTimer = interval(80, w.fireRate());
      }
      e.altTimer -= 1;
      if (e.altTimer <= 0) {
        single(w.bullets, e.x, e.y, aimAngle(e.x, e.y, w.player), 5.5 * w.bulletSpeed(), "laser");
        e.altTimer = interval(55, w.fireRate());
      }
      e.timer -= 1;
      if (e.timer <= 0) {
        e.state = 2;
        e.vx = 0;
        e.vy = -1.2;
      }
    } else {
      e.y += e.vy;
      if (e.y < -60) {
        e.alive = false;
      }
    }
  }

  function meteor(e) {
    e.x += e.vx;
    e.y += e.vy;
    if (offscreen(e)) {
      e.alive = false;
    }
  }

  // 要跟 enemies.py 的 ENTRY_Y 一樣
  var ENTRY_Y = { boss_warden: 130.0, boss_fang: 120.0, boss_dreadnought: 130.0 };

  function entryY(kind) {
    return ENTRY_Y[kind];
  }

  function sway(e, center, amp, speed) {
    e.phase += speed;
    var nx = center + amp * exactSin(e.phase);
    e.vx = nx - e.x;
    e.x = nx;
  }

  // 回傳 true 才可以開火
  function bossPhases(e, w) {
    if (e.state === 0) {
      e.y += 1.5;
      if (e.y >= e.targetY) {
        e.state = 1;
        w.emit("boss", e.x, e.y, e.kind);
        w.emit("phase", e.x, e.y, [e.kind, 0]);
      }
      return false;
    }
    e.phaseTimer += 1;
    var frac = e.hp / e.maxHp;
    var T = R.PHASE_THRESHOLDS;
    var phase;
    if (frac > T[0]) {
      phase = 0;
    } else if (frac > T[1]) {
      phase = 1;
    } else {
      phase = 2;
    }
    if (phase !== e.phaseIndex) {
      w.bossPhaseChange(e, phase, false);
    } else if (e.phaseIndex < 2 && e.phaseTimer >= R.BOSS_PHASE_TIME) {
      // 超時跳下一個 phase，最後一個 phase 沒時限
      e.hp = Math.floor(e.maxHp * T[e.phaseIndex]);
      w.bossPhaseChange(e, e.phaseIndex + 1, true);
    }
    e.fireTimer -= 1;
    e.altTimer -= 1;
    return true;
  }

  // 第 1 關
  function warden(e, w) {
    if (!bossPhases(e, w)) {
      return;
    }
    sway(e, R.WIDTH / 2, 140, 0.012);
    var bs = w.bulletSpeed();
    var d = bossFireRate(w);
    var a;
    if (e.phaseIndex === 0) {
      if (e.fireTimer <= 0) {
        a = aimAngle(e.x, e.y, w.player);
        fan(w.bullets, e.x, e.y + 30, a, 3.4 * bs, 5, 0.6);
        e.fireTimer = interval(50, d);
      }
      if (e.altTimer <= 0) {
        ring(w.bullets, e.x, e.y, 20, 1.9 * bs, e.amp, "big");
        e.amp += 0.3;
        e.altTimer = interval(130, d);
      }
    } else if (e.phaseIndex === 1) {
      if (e.fireTimer <= 0) {
        single(w.bullets, e.x, e.y, e.amp, 2.5 * bs);
        single(w.bullets, e.x, e.y, e.amp + Math.PI, 2.5 * bs);
        e.amp += 0.22;
        e.fireTimer = 5;
      }
      if (e.altTimer <= 0) {
        a = aimAngle(e.x, e.y, w.player);
        fan(w.bullets, e.x, e.y + 30, a, 6.0 * bs, 3, 0.25, "laser");
        e.altTimer = interval(90, d);
      }
    } else {
      if (e.fireTimer <= 0) {
        ring(w.bullets, e.x, e.y, 24, 2.4 * bs, e.amp);
        e.amp += 0.13;
        e.fireTimer = interval(30, d);
      }
      if (e.altTimer <= 0) {
        a = aimAngle(e.x, e.y, w.player);
        single(w.bullets, e.x, e.y + 30, a, 4.2 * bs);
        e.altTimer = 10;
      }
    }
  }

  // 第 3 關，兩台，死一台另一台會暴走
  function fang(e, w) {
    if (!bossPhases(e, w)) {
      return;
    }
    var bs = w.bulletSpeed() * R.FANG_BULLET_SCALE;
    var d = bossFireRate(w);
    var a;
    if (e.rage) {
      d = d * R.RAGE_SPEEDUP;
    }
    var side = 1.0;
    if (e.homeX < R.WIDTH / 2) {
      side = -1.0;
    }
    if (e.phaseIndex < 2) {
      sway(e, e.homeX, 80, 0.02);
    } else {                              // Fang Rush
      var target = Math.min(Math.max(w.player.x + side * 60, R.FANG_RUSH_MARGIN), R.WIDTH - R.FANG_RUSH_MARGIN);
      e.vx = Math.min(Math.max(target - e.x, -3.0), 3.0);
      e.x += e.vx;
    }
    if (e.phaseIndex === 0) {
      if (e.fireTimer <= 0) {
        for (var gun = -1; gun <= 1; gun += 2) {
          var gx = e.x + gun * 50;
          var gy = e.y + 20;
          a = aimAngle(gx, gy, w.player);
          fan(w.bullets, gx, gy, a, 5.5 * bs, 3, 0.2, "laser");
        }
        e.fireTimer = interval(30, d);
      }
      if (e.altTimer <= 0) {
        ring(w.bullets, e.x, e.y, 12, 2.0 * bs, e.amp);
        e.amp += 0.25;
        e.altTimer = interval(60, d);
      }
    } else if (e.phaseIndex === 1) {
      if (e.fireTimer <= 0) {
        for (var k = 0; k < 4; k++) {
          single(w.bullets, e.x, e.y, e.amp + k * HALF_PI, 2.6 * bs);
          single(w.bullets, e.x, e.y, -e.amp + k * HALF_PI + 0.4, 2.2 * bs);
        }
        e.amp += 0.17;
        e.fireTimer = interval(24, d);
      }
    } else {
      if (e.fireTimer <= 0) {
        ring(w.bullets, e.x, e.y, 18, 2.0 * bs, e.amp, "big");
        e.amp += 0.17;
        e.fireTimer = interval(45, d);
      }
      if (e.altTimer <= 0) {
        a = aimAngle(e.x, e.y, w.player);
        single(w.bullets, e.x, e.y + 30, a, 4.4 * bs);
        e.altTimer = R.FANG_RUSH_SHOT_INTERVAL;
      }
    }
  }

  // 第 2、4、5 關
  function dreadnought(e, w) {
    if (!bossPhases(e, w)) {
      return;
    }
    var bs = w.bulletSpeed();
    var d = bossFireRate(w);
    var a;
    if (e.phaseIndex < 2) {
      sway(e, R.WIDTH / 2, 120, 0.015);
    } else {
      sway(e, R.WIDTH / 2, 160, 0.025);
    }
    if (e.phaseIndex === 0) {             // Iron Curtain
      if (e.fireTimer <= 0) {
        if (e.amp) {
          e.amp = 0.0;
        } else {
          e.amp = 1.0;
        }
        fan(w.bullets, e.x, e.y + 30, HALF_PI + e.amp * 0.12, 2.4 * bs, 11, 2.4);
        e.fireTimer = interval(40, d);
      }
      if (e.altTimer <= 0) {
        a = aimAngle(e.x, e.y, w.player);
        fan(w.bullets, e.x, e.y + 30, a, 5.5 * bs, 3, 0.3, "laser");
        e.altTimer = interval(70, d);
      }
    } else if (e.phaseIndex === 1) {      // Bloom
      if (e.fireTimer <= 0) {
        ring(w.bullets, e.x, e.y, 16, 2.3 * bs, e.amp);
        ring(w.bullets, e.x, e.y, 16, 1.9 * bs, -e.amp);
        e.amp += 0.22;
        e.fireTimer = interval(36, d);
      }
    } else {
      if (e.fireTimer <= 0) {
        ring(w.bullets, e.x, e.y, 16, 2.0 * bs, e.amp, "big");
        e.amp += 0.2;
        e.fireTimer = interval(40, d);
      }
      if (e.altTimer <= 0) {
        a = aimAngle(e.x, e.y, w.player);
        fan(w.bullets, e.x, e.y + 30, a, 4.0 * bs, 5, 0.5);
        e.altTimer = interval(28, d);
      }
    }
  }

  var IDLE = 0;
  var WARNING = 1;
  var BOSS_FIGHT = 2;

  function spawnBoss(w, kind, x) {
    var hp = R.BOSS_HP[Math.min(w.stage, R.FINAL_STAGE) - 1];
    var e = new Enemy(kind, x, -60.0, 0, 0, hp);
    e.homeX = x;
    e.targetY = entryY(kind);
    e.fireTimer = 40;
    e.altTimer = 70;
    return e;
  }

  function spawnScoutLine(w) {
    var rng = w.rng;
    var n = 3 + rng.randint(0, 2);
    var spacing = R.WIDTH / (n + 1);
    for (var i = 0; i < n; i++) {
      var e = new Enemy("scout", spacing * (i + 1), -30 - 20 * i, 0, 2.2);
      e.fireTimer = rng.randint(30, 90);
      w.enemies.push(e);
    }
  }

  function spawnScoutVee(w) {
    var rng = w.rng;
    var cx = rng.uniform(140, R.WIDTH - 140);
    for (var i = -2; i < 3; i++) {
      var e = new Enemy("scout", cx + i * 45, -30 - Math.abs(i) * 35, 0, 2.4);
      e.fireTimer = rng.randint(30, 90);
      w.enemies.push(e);
    }
  }

  function spawnWeavers(w) {
    var rng = w.rng;
    var amp = rng.uniform(50, 90);
    var sides = [-1, 1];
    for (var i = 0; i < 2; i++) {
      var side = sides[i];
      var e = new Enemy("weaver", 0, -30, 0, 1.6);
      e.homeX = R.WIDTH / 2 + side * rng.uniform(70, 150);
      e.amp = amp;
      if (side < 0) {
        e.phase = 0;
      } else {
        e.phase = Math.PI;
      }
      e.x = e.homeX + amp * exactSin(e.phase);
      e.fireTimer = rng.randint(40, 100);
      w.enemies.push(e);
    }
  }

  function spawnDivers(w) {
    var rng = w.rng;
    var n = rng.randint(2, 3);
    for (var i = 0; i < n; i++) {
      var e = new Enemy("diver", rng.uniform(60, R.WIDTH - 60), -30 - 40 * i, 0, 3.0);
      e.targetY = rng.uniform(70, 200);
      w.enemies.push(e);
    }
  }

  function spawnMeteors(w) {
    var rng = w.rng;
    var n = rng.randint(2, 4);
    for (var i = 0; i < n; i++) {
      var kind = "meteor_medium";
      if (rng.chance(0.4)) {
        kind = "meteor_big";
      }
      var x = rng.uniform(40, R.WIDTH - 40);
      var y = -40 - rng.uniform(0, 80);
      var vx = rng.uniform(-1.2, 1.2);
      var vy = rng.uniform(1.5, 3.0);
      w.enemies.push(new Enemy(kind, x, y, vx, vy));
    }
  }

  function spawnGunship(w) {
    var rng = w.rng;
    var e = new Enemy("gunship", rng.uniform(100, R.WIDTH - 100), -40, 0, 1.5);
    e.targetY = rng.uniform(110, 210);
    e.fireTimer = 60;
    e.altTimer = 40;
    w.enemies.push(e);
  }

  // 位置不抽亂數，但 HP 進位會抽
  function spawnAdds(w, kinds, gap) {
    var first = w.enemies.length;
    var n = kinds.length;
    for (var i = 0; i < n; i++) {
      var kind = kinds[i];
      var x = R.WIDTH * (i + 1) / (n + gap);
      var e;
      if (kind === "weaver") {
        e = new Enemy(kind, x, -30, 0, 1.6);
        e.amp = 70.0;
        e.fireTimer = 70;
      } else if (kind === "diver") {
        e = new Enemy(kind, x, -30, 0, 3.0);
        e.targetY = 150.0;
      } else if (kind === "gunship") {
        e = new Enemy(kind, x, -40, 0, 1.5);
        e.targetY = 160.0;
        e.fireTimer = 60;
        e.altTimer = 40;
      } else if (kind === "scout") {
        e = new Enemy(kind, x, -30, 0, 2.2);
        e.fireTimer = 60;
      } else {
        e = new Enemy(kind, x, -40, 0, 2.0);
      }
      w.enemies.push(e);
    }
    var density = w.stageFactor(R.STAGE_BULLET_DENSITY);
    for (var j = first; j < w.enemies.length; j++) {
      var a = w.enemies[j];
      a.hp = w.stageHp(a.maxHp);
      a.maxHp = a.hp;
      a.fireTimer = Math.floor(a.fireTimer / density);
    }
  }

  class Director {
    constructor() {
      this.state = IDLE;
      this.waveTimer = 90;
      this.warnTimer = 0;
      this.lateDone = false;      // R.BOSS_LATE_ADDS 一場只出一次
    }

    update(w) {
      if (this.state === IDLE) {
        if (w.stageFrame >= R.BOSS_TIME) {
          this.state = WARNING;
          this.warnTimer = R.BOSS_WARNING_FRAMES;
          w.emit("warning", R.WIDTH / 2, R.HEIGHT / 2, w.stage);
          return;
        }
        this.waveTimer -= 1;
        if (this.waveTimer <= 0) {
          this.spawnWave(w);
          var base = Math.max(R.WAVE_INTERVAL_MIN, R.WAVE_INTERVAL_START /
                              (w.difficulty() * w.stageFactor(R.STAGE_ENEMY_COUNT)));
          this.waveTimer = Math.floor(base * w.rng.uniform(0.8, 1.2));
        }
      } else if (this.state === WARNING) {
        this.warnTimer -= 1;
        if (this.warnTimer <= 0) {
          var kind = R.BOSS_ORDER[Math.min(w.stage, R.FINAL_STAGE) - 1];
          if (R.BOSS_COUNT[kind] === 2) {
            w.enemies.push(spawnBoss(w, kind, R.WIDTH / 2 - R.TWIN_OFFSET));
            w.enemies.push(spawnBoss(w, kind, R.WIDTH / 2 + R.TWIN_OFFSET));
          } else {
            w.enemies.push(spawnBoss(w, kind, R.WIDTH / 2));
          }
          this.state = BOSS_FIGHT;
          this.lateDone = false;
          spawnAdds(w, R.BOSS_ADDS[Math.min(w.stage, R.FINAL_STAGE) - 1], 1);
        }
      } else if (this.state === BOSS_FIGHT) {
        if (!this.lateDone) {
          for (var i = 0; i < w.enemies.length; i++) {
            var b = w.enemies[i];
            if (b.alive && b.isBoss && b.hp * 100 <= b.maxHp * R.BOSS_LATE_ADD_PERCENT) {
              this.lateDone = true;
              spawnAdds(w, R.BOSS_LATE_ADDS[Math.min(w.stage, R.FINAL_STAGE) - 1], 2);
              break;
            }
          }
        }
      }
    }

    bossDefeated() {
      this.state = IDLE;
      this.waveTimer = 150;
    }

    spawnWave(w) {
      var allowGunship = w.stageFrame > R.GUNSHIP_AFTER;
      var choices = [];
      for (var i = 0; i < R.WAVES.length; i++) {
        if (R.WAVES[i][0] !== "gunship" || allowGunship) {
          choices.push(R.WAVES[i]);
        }
      }
      var first = w.enemies.length;
      var name = w.rng.weighted(choices);
      if (name === "scout_line") {
        spawnScoutLine(w);
      } else if (name === "scout_vee") {
        spawnScoutVee(w);
      } else if (name === "weavers") {
        spawnWeavers(w);
      } else if (name === "divers") {
        spawnDivers(w);
      } else if (name === "meteors") {
        spawnMeteors(w);
      } else if (name === "gunship") {
        spawnGunship(w);
      }
      var density = w.stageFactor(R.STAGE_BULLET_DENSITY);
      for (var j = first; j < w.enemies.length; j++) {
        var e = w.enemies[j];
        e.hp = w.stageHp(e.maxHp);
        e.maxHp = e.hp;
        e.fireTimer = Math.floor(e.fireTimer / density);
      }
    }
  }

  class World {
    constructor(seed) {
      this.rng = new Rng(seed);
      this.reset(seed);
    }

    reset(seed) {
      this.rng.seed(seed);
      this.player = new Player();
      this.enemies = [];
      this.bullets = [];
      this.shots = [];
      this.items = [];
      this.director = new Director();
      this.events = [];
      this.frame = 0;
      this.stage = 1;
      this.stageFrame = 0;
      this.score = 0;
      this.cancelScore = 0;
      this.graze = 0;
      this.done = false;
      this.cleared = false;
    }

    difficulty() {
      var progress = Math.min(this.stageFrame / R.BOSS_TIME, 1.0);
      return R.DIFFICULTY_SCALE * (1.0 + R.DIFFICULTY_IN_STAGE * progress);
    }

    stageFactor(table) {
      return table[Math.min(this.stage, table.length) - 1];
    }

    fireRate() {
      return this.difficulty() * this.stageFactor(R.STAGE_BULLET_DENSITY);
    }

    stageHp(base) {
      var hp = base * this.stageFactor(R.STAGE_ENEMY_HP);
      var whole = Math.floor(hp);
      if (hp > whole && this.rng.random() < hp - whole) {
        whole += 1;
      }
      return whole;
    }

    bulletSpeed() {
      return 0.85 + 0.15 * this.difficulty();
    }

    emit(name, x, y, value) {
      if (value === undefined) {
        value = null;
      }
      this.events.push([name, x, y, value]);
    }

    step(dx, dy, bomb) {
      if (this.done) {
        return;
      }
      this.events = [];
      this.frame += 1;
      this.stageFrame += 1;
      var p = this.player;
      var i;

      p.move(dx, dy);
      if (bomb && p.bombs > 0) {
        this.bomb(false);
      }
      if (p.invuln > 0) {
        p.invuln -= 1;
      }
      if (p.power > 1) {
        p.powerTimer += 1;
        if (p.powerTimer >= R.POWER_DECAY_FRAMES) {
          p.power -= 1;
          p.powerTimer = 0;
          this.emit("power_down", p.x, p.y, p.power);
        }
      } else {
        p.powerTimer = 0;
      }
      p.fireCooldown -= 1;
      if (p.fireCooldown <= 0) {
        var newShots = p.shots();
        for (i = 0; i < newShots.length; i++) {
          this.shots.push(newShots[i]);
        }
        p.fireCooldown = R.FIRE_INTERVAL;
        this.emit("shoot", p.x, p.y, p.power);
      }

      this.director.update(this);
      var enemiesNow = copyList(this.enemies);
      for (i = 0; i < enemiesNow.length; i++) {
        if (enemiesNow[i].alive) {
          enemiesNow[i].update(this);
        }
      }
      for (i = 0; i < this.shots.length; i++) {
        this.shots[i].update();
      }
      for (i = 0; i < this.bullets.length; i++) {
        this.bullets[i].update();
      }
      for (i = 0; i < this.items.length; i++) {
        this.items[i].update(p);
      }

      this.shotsVsEnemies();
      this.playerCollisions();
      this.pickups();

      this.enemies = keepAlive(this.enemies);
      this.bullets = keepAlive(this.bullets);
      this.shots = keepAlive(this.shots);
      this.items = keepAlive(this.items);
      if (p.hp <= 0) {
        this.done = true;
        this.emit("gameover", p.x, p.y, this.score);
      }
    }

    shotsVsEnemies() {
      for (var i = 0; i < this.shots.length; i++) {
        var s = this.shots[i];
        if (!s.alive) {
          continue;
        }
        // length 不要先存起來，剛裂開的隕石也要打得到
        for (var j = 0; j < this.enemies.length; j++) {
          var e = this.enemies[j];
          if (!e.alive || !e.damageable()) {
            continue;
          }
          var dx = e.x - s.x;
          var dy = e.y - s.y;
          var rr = e.radius + R.SHOT_RADIUS;
          if (dx * dx + dy * dy < rr * rr) {
            s.alive = false;
            this.damageEnemy(e, R.SHOT_DAMAGE);
            break;
          }
        }
      }
    }

    damageEnemy(e, amount) {
      e.hp -= amount;
      e.flash = 3;
      if (e.hp > 0) {
        this.emit("hit", e.x, e.y, e.kind);
        return;
      }
      e.alive = false;
      this.score += e.score;
      this.emit("explode", e.x, e.y, e.kind);
      var rng = this.rng;
      if (e.isBoss) {
        for (var i = 0; i < R.BOSS_ITEM_DROPS; i++) {
          var x = e.x + rng.uniform(-60, 60);
          var y = e.y + rng.uniform(-30, 30);
          this.items.push(new Item(x, y, rng.weighted(ITEM_CHOICES)));
        }
        this.cancelBullets(null);
        if (this.lastStageBoss(e)) {
          if (this.stage >= R.FINAL_STAGE) {
            this.allClear(e);
          } else {
            this.nextStage();
            this.emit("boss_down", e.x, e.y, this.stage);
          }
        }
        return;
      }
      if (e.drop > 0 && rng.chance(e.drop)) {
        this.items.push(new Item(e.x, e.y, rng.weighted(ITEM_CHOICES)));
      }
      var child = splitKind(e.kind);
      if (child !== null) {
        for (var side = -1; side <= 1; side += 2) {
          this.enemies.push(new Enemy(child, e.x + side * 10, e.y, side * 1.2 + e.vx * 0.5, e.vy,
                                      this.stageHp(R.ENEMIES[child].hp)));
        }
      }
    }

    bossPhaseChange(e, phase, timedOut) {
      e.phaseIndex = phase;
      e.phaseTimer = 0;
      e.fireTimer = 40;
      e.altTimer = 70;
      this.cancelBullets(null);
      if (!timedOut) {
        this.score += R.PHASE_BONUS;
      }
      this.emit("phase", e.x, e.y, [e.kind, phase]);
    }

    // 還有另一台的話讓它暴走，回傳 false
    lastStageBoss(gone) {
      var others = [];
      for (var i = 0; i < this.enemies.length; i++) {
        var o = this.enemies[i];
        if (o !== gone && o.alive && o.isBoss) {
          others.push(o);
        }
      }
      for (var j = 0; j < others.length; j++) {
        if (!others[j].rage) {
          others[j].rage = true;
          this.emit("rage", others[j].x, others[j].y, others[j].kind);
        }
      }
      return others.length === 0;
    }

    allClear(e) {
      this.cleared = true;
      this.score += R.CLEAR_BONUS + R.CLEAR_BONUS_PER_HP * this.player.hp;
      this.done = true;
      this.emit("clear", e.x, e.y, true);
    }

    nextStage() {
      this.stage += 1;
      this.stageFrame = 0;
      this.director.bossDefeated();
    }

    playerCollisions() {
      var p = this.player;
      var i, dx, dy, rr;
      for (i = 0; i < this.bullets.length; i++) {
        var b = this.bullets[i];
        if (!b.alive) {
          continue;
        }
        dx = b.x - p.x;
        dy = b.y - p.y;
        var d2 = dx * dx + dy * dy;
        rr = R.PLAYER_RADIUS + b.r;
        if (d2 < rr * rr) {
          if (p.invuln === 0) {
            b.alive = false;
            this.hitPlayer();
          }
        } else if (!b.grazed) {
          var gr = R.PLAYER_GRAZE_RADIUS + b.r;
          if (d2 < gr * gr) {
            b.grazed = true;
            this.graze += 1;
            this.score += R.GRAZE_SCORE;
            this.emit("graze", b.x, b.y);
          }
        }
      }
      for (i = 0; i < this.enemies.length; i++) {
        var e = this.enemies[i];
        if (!e.alive) {
          continue;
        }
        dx = e.x - p.x;
        dy = e.y - p.y;
        rr = R.PLAYER_RADIUS + e.radius * R.ENEMY_CONTACT_SCALE;
        if (dx * dx + dy * dy < rr * rr && p.invuln === 0) {
          if (!e.isBoss) {
            this.damageEnemy(e, R.CONTACT_DAMAGE_TO_ENEMY);
          }
          this.hitPlayer();
        }
      }
    }

    hitPlayer() {
      var p = this.player;
      if (p.shield) {
        p.shield = false;
        p.invuln = R.SHIELD_INVULN_FRAMES;
        this.cancelBullets(90.0);
        this.emit("shield", p.x, p.y);
        return;
      }
      if (R.AUTO_BOMB && p.bombs > 0) {
        this.bomb(true);
        return;
      }
      p.hp -= 1;
      p.power = Math.max(1, p.power - 1);
      p.powerTimer = 0;
      p.invuln = R.INVULN_FRAMES;
      this.emit("hurt", p.x, p.y, p.hp);
    }

    bomb(auto) {
      var p = this.player;
      p.bombs -= 1;
      p.invuln = Math.max(p.invuln, R.BOMB_INVULN_FRAMES);
      this.emit("bomb", p.x, p.y, auto);
      this.cancelBullets(null);
      var enemiesNow = copyList(this.enemies);
      for (var i = 0; i < enemiesNow.length; i++) {
        var e = enemiesNow[i];
        if (e.alive && e.damageable()) {
          this.damageEnemy(e, R.BOMB_DAMAGE);
        }
      }
    }

    // radius 是 null 就全消
    cancelBullets(radius) {
      var p = this.player;
      for (var i = 0; i < this.bullets.length; i++) {
        var b = this.bullets[i];
        if (!b.alive) {
          continue;
        }
        if (radius !== null) {
          var dx = b.x - p.x;
          var dy = b.y - p.y;
          if (dx * dx + dy * dy > radius * radius) {
            continue;
          }
        }
        b.alive = false;
        this.score += R.BULLET_CANCEL_SCORE;
        this.cancelScore += R.BULLET_CANCEL_SCORE;
        this.emit("cancel", b.x, b.y);
      }
    }

    pickups() {
      var p = this.player;
      var rr = R.ITEM_PICKUP_RADIUS * R.ITEM_PICKUP_RADIUS;
      for (var i = 0; i < this.items.length; i++) {
        var it = this.items[i];
        if (!it.alive) {
          continue;
        }
        var dx = it.x - p.x;
        var dy = it.y - p.y;
        if (dx * dx + dy * dy >= rr) {
          continue;
        }
        it.alive = false;
        var k = it.kind;
        if (k === R.ITEM_POWER) {
          p.powerTimer = 0;
          if (p.power < R.PLAYER_MAX_POWER) {
            p.power += 1;
          } else {
            this.score += 200;
          }
        } else if (k === R.ITEM_HEAL) {
          p.hp = Math.min(p.hp + 1, R.PLAYER_MAX_HP);
        } else if (k === R.ITEM_SHIELD) {
          p.shield = true;
        } else if (k === R.ITEM_BOMB) {
          p.bombs = Math.min(p.bombs + 1, R.PLAYER_MAX_BOMBS);
        } else {
          this.score += R.ITEM_SCORE_VALUE;
        }
        this.emit("pickup", it.x, it.y, k);
      }
    }
  }

  S.World = World;
  // 只給 check-sim 比對用
  S.SimForCheck = {
    PI: PI, HALF_PI: HALF_PI, QUARTER_PI: QUARTER_PI, TAN_PI_8: TAN_PI_8, TAU: TAU,
    SIN_COEFFS: SIN_COEFFS, COS_COEFFS: COS_COEFFS, ATAN_COEFFS: ATAN_COEFFS,
    ENTRY_Y: ENTRY_Y, SPLITS: SPLITS,
    sin: exactSin, cos: exactCos, atan2: exactAtan2
  };
  S.Director = { WARNING: WARNING, BOSS_FIGHT: BOSS_FIGHT };
})(this.Shmup = this.Shmup || {});
