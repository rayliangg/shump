(function (S) {
  "use strict";
  var R = S.RULES;
  var ASSET_ROOT = "../assets/images/";
  var IMAGES = {
    ship: "player/ship.png", life: "ui/life.png",
    scout: "enemies/scout.png", weaver: "enemies/weaver.png", diver: "enemies/diver.png",
    gunship: "enemies/gunship.png",
    boss_warden: "enemies/boss_warden.png",
    boss_fang: "enemies/boss_fang.png",
    meteor_big: "enemies/meteor_big.png", meteor_medium: "enemies/meteor_medium.png",
    meteor_small: "enemies/meteor_small.png",
    laser: "projectiles/player_laser.png", laser_max: "projectiles/player_laser_max.png",
    enemy_laser: "projectiles/enemy_laser.png", shield: "effects/shield.png",
    item0: "items/power.png", item1: "items/heal.png", item2: "items/shield.png",
    item3: "items/bomb.png", item4: "items/score.png",
    bg0: "backgrounds/dark_purple.png", bg1: "backgrounds/blue.png",
    bg2: "backgrounds/purple.png", bg3: "backgrounds/black.png"
  };
  // DREADNOUGHT 沒圖，WARDEN 染色來用
  var RECOLOR_KEY = "boss_dreadnought";
  var RECOLOR_FROM = "boss_warden";
  var RECOLOR_COLOR = "rgb(255,120,110)";
  var ENEMY_WIDTH_SCALE = 2.7;
  var PANEL_W = 280;
  var ITEM_COLORS = ["#ffd23c", "#5aff78", "#6ec8ff", "#ff5a5a", "#fff096"];
  var ITEM_LABELS = ["POWER UP", "+1 HP", "SHIELD", "+1 BOMB", "+500"];
  var BULLET_COLORS = { orb: [255, 70, 130], big: [180, 90, 255] };
  var FONT = "'KenVector', 'Trebuchet MS', sans-serif";

  // 特效用的，不影響遊戲
  function rand(a, b) {
    return a + Math.random() * (b - a);
  }

  function padScore(n) {
    return ("000000000" + n).slice(-9);
  }

  function recolor(img, color) {
    var c = document.createElement("canvas");
    c.width = img.width;
    c.height = img.height;
    var g = c.getContext("2d");
    g.drawImage(img, 0, 0);
    g.globalCompositeOperation = "multiply";
    g.fillStyle = color;
    g.fillRect(0, 0, c.width, c.height);
    g.globalCompositeOperation = "destination-in";
    g.drawImage(img, 0, 0);
    return c;
  }

  class Renderer {
    constructor(canvas) {
      this.ctx = canvas.getContext("2d");
      this.images = {};
      this.glows = {};
      this.particles = [];
      this.rings = [];
      this.popups = [];
      this.shake = 0;
      this.flash = 0;
      this.bombLight = 0;
      this.bank = 0;
      this.tick = 0;
      this.scroll = 0;
      this.banner = null;
      this.subtitle = null;
      this.imagesLeft = 0;
      this.loadDone = null;
      this.stars = [];
      for (var i = 0; i < 95; i++) {
        var near = (i >= 60);
        var star = { x: rand(0, R.WIDTH), y: rand(0, R.HEIGHT), v: 0, s: 1, a: 0.45 };
        if (near) {
          star.v = 2.6 * rand(0.8, 1.2);
          star.s = 2;
          star.a = 0.8;
        } else {
          star.v = 1.2 * rand(0.8, 1.2);
        }
        this.stars.push(star);
      }
    }

    // 圖載入失敗也會呼叫 done
    load(done) {
      this.loadDone = done;
      this.imagesLeft = 0;
      var key;
      for (key in IMAGES) {
        this.imagesLeft += 1;
      }
      var self = this;
      for (key in IMAGES) {
        var img = new Image();
        img.onload = function () {
          self.imageFinished();
        };
        img.onerror = function () {
          self.imageFinished();
        };
        img.src = ASSET_ROOT + IMAGES[key];
        this.images[key] = img;
      }
    }

    imageFinished() {
      this.imagesLeft -= 1;
      if (this.imagesLeft !== 0) {
        return;
      }
      var src = this.images[RECOLOR_FROM];
      if (src && src.width) {
        this.images[RECOLOR_KEY] = recolor(src, RECOLOR_COLOR);
      }
      this.loadDone();
    }

    glow(radius, kind) {
      var key = kind + radius;
      if (this.glows[key]) {
        return this.glows[key];
      }
      var col = BULLET_COLORS[kind];
      var rgb = col[0] + "," + col[1] + "," + col[2];
      var size = radius * 4;
      var c = document.createElement("canvas");
      c.width = size;
      c.height = size;
      var g = c.getContext("2d");
      var mid = size / 2;
      var grad = g.createRadialGradient(mid, mid, 0, mid, mid, mid);
      grad.addColorStop(0, "rgba(255,255,255,1)");
      grad.addColorStop(0.22, "rgba(255,255,255,1)");
      grad.addColorStop(0.3, "rgba(" + rgb + ",1)");
      grad.addColorStop(0.5, "rgba(" + rgb + ",0.35)");
      grad.addColorStop(1, "rgba(" + rgb + ",0)");
      g.fillStyle = grad;
      g.fillRect(0, 0, size, size);
      this.glows[key] = c;
      return c;
    }

    sparks(x, y, color, count, speed, life, size) {
      for (var i = 0; i < count; i++) {
        if (this.particles.length >= 600) {
          break;
        }
        var a = rand(0, Math.PI * 2);
        var s = rand(0.3, 1) * speed;
        var n = Math.floor(rand(life * 0.6, life));
        this.particles.push({ x: x, y: y, vx: Math.cos(a) * s, vy: Math.sin(a) * s,
                              life: n, max: n, size: size, color: color });
      }
    }

    ring(x, y, color, speed, life, width) {
      this.rings.push({ x: x, y: y, r: 4, speed: speed, life: life, max: life, color: color, w: width });
    }

    explosion(x, y, big) {
      var k = 1;
      if (big) {
        k = 2.2;
      }
      this.ring(x, y, "255,220,160", 5 * k, Math.floor(18 * k), 3);
      this.sparks(x, y, "255,200,80", Math.floor(16 * k), 5 * k, Math.floor(28 * k), 3);
      this.sparks(x, y, "255,90,40", Math.floor(10 * k), 3 * k, Math.floor(36 * k), 4);
      this.sparks(x, y, "255,255,255", Math.floor(6 * k), 7 * k, 12, 2);
      if (big) {
        this.shake = Math.max(this.shake, 9);
        this.flash = 10;
      } else {
        this.shake = Math.max(this.shake, 2.5);
      }
    }

    reset() {
      this.particles = [];
      this.rings = [];
      this.popups = [];
      this.shake = 0;
      this.flash = 0;
      this.bombLight = 0;
      this.subtitle = null;
      this.banner = { text: "STAGE 1", left: 120, color: "#ffe65a" };
    }

    handleEvents(events) {
      for (var i = 0; i < events.length; i++) {
        var name = events[i][0];
        var x = events[i][1];
        var y = events[i][2];
        var v = events[i][3];
        if (name === "explode") {
          this.explosion(x, y, R.ENEMIES[v].boss === true);
          if (v === "gunship" || v === "meteor_big") {
            this.shake = Math.max(this.shake, 5);
          }
        } else if (name === "hit") {
          this.sparks(x, y, "255,255,200", 3, 3, 10, 2);
        } else if (name === "hurt") {
          this.shake = Math.max(this.shake, 12);
          this.sparks(x, y, "255,80,80", 20, 6, 30, 3);
          this.ring(x, y, "255,80,80", 6, 20, 4);
        } else if (name === "shield") {
          this.ring(x, y, "120,200,255", 8, 22, 5);
        } else if (name === "bomb") {
          this.ring(x, y, "255,255,255", 14, 40, 8);
          this.ring(x, y, "255,120,120", 10, 45, 4);
          this.flash = 8;
          this.shake = Math.max(this.shake, 8);
          if (v) {
            this.banner = { text: "AUTO BOMB", left: 50, color: "#ff7878" };
          } else {
            this.banner = { text: "BOMB", left: 50, color: "#ff7878" };
            this.bombLight = 30;                   // frame 數，自動炸彈不亮
          }
        } else if (name === "cancel") {
          this.sparks(x, y, "255,240,150", 2, 1.5, 20, 2);
        } else if (name === "graze") {
          this.sparks(x, y, "200,220,255", 2, 2, 8, 2);
        } else if (name === "pickup") {
          this.sparks(x, y, "255,255,255", 10, 3, 20, 2);
          this.popups.push({ text: ITEM_LABELS[v], color: ITEM_COLORS[v], x: x, y: y - 16, life: 50 });
        } else if (name === "warning") {
          this.banner = { text: "WARNING", left: R.BOSS_WARNING_FRAMES, color: "#ff3c3c" };
        } else if (name === "boss") {
          this.banner = { text: R.BOSS_NAMES[v], left: 100, color: "#ff7878" };
        } else if (name === "phase") {
          // v = [boss 種類, phase]
          var phaseName = R.PHASE_NAMES[v[0]][v[1]].toUpperCase();
          this.subtitle = { text: "PHASE " + (v[1] + 1) + "  " + phaseName, left: 150 };
        } else if (name === "boss_down") {
          this.banner = { text: "STAGE " + v, left: 150, color: "#ffe65a" };
          this.subtitle = null;
        } else if (name === "clear") {
          this.banner = { text: "ALL CLEAR", left: 600, color: "#ffe65a" };
          this.subtitle = null;
        } else if (name === "rage") {
          this.banner = { text: "RAGE MODE", left: 90, color: "#ff5050" };
        }
      }
    }

    updateEffects() {
      var i;
      var keepParticles = [];
      for (i = 0; i < this.particles.length; i++) {
        var p = this.particles[i];
        p.life -= 1;
        if (p.life > 0) {
          p.vx *= 0.9;
          p.vy *= 0.9;
          p.x += p.vx;
          p.y += p.vy;
          keepParticles.push(p);
        }
      }
      this.particles = keepParticles;

      var keepRings = [];
      for (i = 0; i < this.rings.length; i++) {
        var g = this.rings[i];
        g.r += g.speed;
        g.life -= 1;
        if (g.life > 0) {
          keepRings.push(g);
        }
      }
      this.rings = keepRings;

      var keepPopups = [];
      for (i = 0; i < this.popups.length; i++) {
        var t = this.popups[i];
        t.y -= 0.8;
        t.life -= 1;
        if (t.life > 0) {
          keepPopups.push(t);
        }
      }
      this.popups = keepPopups;

      this.shake *= 0.85;
      if (this.shake < 0.3) {
        this.shake = 0;
      }
      if (this.flash) {
        this.flash -= 1;
      }
    }

    sprite(key, x, y, width, angle, alpha) {
      var img = this.images[key];
      if (!img || !img.width) {
        return;
      }
      var w = width;
      if (!w) {
        w = img.width;
      }
      var h = img.height * w / img.width;
      var ctx = this.ctx;
      if (alpha !== undefined) {
        ctx.globalAlpha = alpha;
      }
      if (angle) {
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(angle);
        ctx.drawImage(img, -w / 2, -h / 2, w, h);
        ctx.restore();
      } else {
        ctx.drawImage(img, x - w / 2, y - h / 2, w, h);
      }
      if (alpha !== undefined) {
        ctx.globalAlpha = 1;
      }
    }

    text(str, size, x, y, color, align, baseline) {
      var ctx = this.ctx;
      if (!align) {
        align = "center";
      }
      if (!baseline) {
        baseline = "top";
      }
      ctx.font = size + "px " + FONT;
      ctx.textAlign = align;
      ctx.textBaseline = baseline;
      ctx.fillStyle = "rgba(0,0,0,0.8)";
      ctx.fillText(str, x + 2, y + 2);
      ctx.fillStyle = color;
      ctx.fillText(str, x, y);
    }

    draw(world, hud) {
      var ctx = this.ctx;
      var i;
      this.tick += 1;
      var boost = 1;
      if (world.director.state === S.Director.WARNING) {
        boost = 3;
      }

      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, R.WIDTH, R.HEIGHT);
      ctx.clip();                      // 不然震動會畫到旁邊的面板
      ctx.fillStyle = "#000";
      ctx.fillRect(0, 0, R.WIDTH, R.HEIGHT);
      if (this.shake) {
        ctx.translate(rand(-this.shake, this.shake), rand(-this.shake, this.shake));
      }
      var bg = this.images["bg" + ((world.stage - 1) % 4)];
      this.scroll = (this.scroll + 0.6 * boost) % 256;
      if (bg && bg.width) {
        for (var ty = this.scroll - 256; ty < R.HEIGHT; ty += 256) {
          for (var tx = 0; tx < R.WIDTH; tx += 256) {
            ctx.drawImage(bg, tx, ty);
          }
        }
      }
      for (i = 0; i < this.stars.length; i++) {
        var s = this.stars[i];
        s.y += s.v * boost;
        if (s.y > R.HEIGHT) {
          s.y = -2;
          s.x = rand(0, R.WIDTH);
        }
        ctx.fillStyle = "rgba(220,230,255," + s.a + ")";
        ctx.fillRect(s.x, s.y, s.s, s.s + 1);
      }

      this.drawItems(world);
      this.drawShots(world);
      this.drawEnemies(world);
      this.drawPlayer(world.player);
      this.drawBullets(world);
      this.updateEffects();
      this.drawEffects();
      ctx.restore();

      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, R.WIDTH, R.HEIGHT);
      ctx.clip();
      if (this.flash) {
        ctx.fillStyle = "rgba(255,255,255," + (0.07 * this.flash) + ")";
        ctx.fillRect(0, 0, R.WIDTH, R.HEIGHT);
      }
      this.drawPlayfieldHud(world);
      ctx.restore();
      this.drawPanel(world, hud);
    }

    drawPlayer(p) {
      var ctx = this.ctx;
      this.bank += (p.moveX * -0.24 - this.bank) * 0.25;
      var cx = p.x;
      var cy = p.y + R.PLAYER_HALF_H - 4;
      var flick = 10 + (this.tick % 4) * 3;
      ctx.fillStyle = "#ff9628";
      ctx.beginPath();
      ctx.moveTo(cx - 6, cy);
      ctx.lineTo(cx + 6, cy);
      ctx.lineTo(cx, cy + flick);
      ctx.fill();
      ctx.fillStyle = "#fff0a0";
      ctx.beginPath();
      ctx.moveTo(cx - 3, cy);
      ctx.lineTo(cx + 3, cy);
      ctx.lineTo(cx, cy + flick / 2);
      ctx.fill();
      var blink = false;
      if (p.invuln && Math.floor(p.invuln / 4) % 2 === 1) {
        blink = true;
      }
      if (!blink) {
        this.sprite("ship", p.x, p.y, R.PLAYER_HALF_W * 2, this.bank);
      }
      if (p.shield) {
        this.sprite("shield", p.x, p.y - 4, 74 + 4 * Math.sin(this.tick * 0.2), 0, 0.67);
      }
      ctx.beginPath();
      ctx.arc(p.x, p.y, R.PLAYER_RADIUS + 2, 0, Math.PI * 2);
      ctx.fillStyle = "#ff3c3c";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(p.x, p.y, R.PLAYER_RADIUS, 0, Math.PI * 2);
      ctx.fillStyle = "#fff";
      ctx.fill();
    }

    drawEnemies(world) {
      var ctx = this.ctx;
      for (var i = 0; i < world.enemies.length; i++) {
        var e = world.enemies[i];
        var w = e.radius * ENEMY_WIDTH_SCALE;
        var angle = 0;
        var x = e.x;
        if (e.kind.indexOf("meteor") === 0) {
          angle = ((e.age * 3 + e.homeX) % 360) * Math.PI / 180;
        }
        if (e.kind === "diver" && e.state === 1) {
          x += rand(-2, 2);
        }
        this.sprite(e.kind, x, e.y, w, angle);
        if (e.flash) {
          ctx.globalCompositeOperation = "lighter";
          this.sprite(e.kind, x, e.y, w, angle, 0.45);
          ctx.globalCompositeOperation = "source-over";
        }
      }
    }

    drawBullets(world) {
      var ctx = this.ctx;
      for (var i = 0; i < world.bullets.length; i++) {
        var b = world.bullets[i];
        if (b.kind === "laser") {
          this.sprite("enemy_laser", b.x, b.y, 9, Math.atan2(b.vy, b.vx) + Math.PI / 2);
        } else {
          var g = this.glow(b.r, b.kind);
          ctx.drawImage(g, b.x - g.width / 2, b.y - g.height / 2);
        }
      }
    }

    drawShots(world) {
      var key = "laser";
      if (world.player.power >= R.PLAYER_MAX_POWER) {
        key = "laser_max";
      }
      for (var i = 0; i < world.shots.length; i++) {
        var s = world.shots[i];
        this.sprite(key, s.x, s.y, 8, Math.atan2(s.vx, -s.vy));
      }
    }

    drawItems(world) {
      var ctx = this.ctx;
      for (var i = 0; i < world.items.length; i++) {
        var it = world.items[i];
        var bob = 3 * Math.sin((it.age + it.x) * 0.12);
        ctx.strokeStyle = ITEM_COLORS[it.kind];
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.arc(it.x, it.y + bob, R.ITEM_RADIUS + 3 + 2 * Math.sin(this.tick * 0.2), 0, Math.PI * 2);
        ctx.stroke();
        this.sprite("item" + it.kind, it.x, it.y + bob, 24);
      }
    }

    drawEffects() {
      var ctx = this.ctx;
      var i;
      for (i = 0; i < this.particles.length; i++) {
        var p = this.particles[i];
        var k = p.life / p.max;
        var s = Math.max(1, p.size * (0.4 + 0.6 * k));
        ctx.fillStyle = "rgba(" + p.color + "," + k + ")";
        ctx.fillRect(p.x - s / 2, p.y - s / 2, s, s);
      }
      for (i = 0; i < this.rings.length; i++) {
        var g = this.rings[i];
        var kk = g.life / g.max;
        ctx.strokeStyle = "rgba(" + g.color + "," + kk + ")";
        ctx.lineWidth = Math.max(1, g.w * kk);
        ctx.beginPath();
        ctx.arc(g.x, g.y, g.r, 0, Math.PI * 2);
        ctx.stroke();
      }
      for (i = 0; i < this.popups.length; i++) {
        var t = this.popups[i];
        ctx.globalAlpha = Math.min(1, t.life / 30);
        this.text(t.text, 12, t.x, t.y, t.color, "center", "middle");
        ctx.globalAlpha = 1;
      }
    }

    drawPlayfieldHud(world) {
      var ctx = this.ctx;
      var bosses = [];
      for (var i = 0; i < world.enemies.length; i++) {
        var e = world.enemies[i];
        if (e.isBoss && e.alive && e.state > 0) {
          bosses.push(e);
        }
      }
      var shown = Math.min(bosses.length, 2);
      for (var j = 0; j < shown; j++) {
        var boss = bosses[j];
        this.drawBossBar(boss, 22 + j * 20);
        var mx = Math.min(Math.max(boss.x, 14), R.WIDTH - 14);
        ctx.fillStyle = "#ff465a";
        ctx.beginPath();
        ctx.moveTo(mx - 7, R.HEIGHT);
        ctx.lineTo(mx + 7, R.HEIGHT);
        ctx.lineTo(mx, R.HEIGHT - 9);
        ctx.fill();
        this.text("ENEMY", 9, mx, R.HEIGHT - 22, "#ff7882");
      }
      if (this.subtitle) {
        this.text(this.subtitle.text, 13, R.WIDTH - 10, 26 + 20 * shown, "#ffc878", "right");
        this.subtitle.left -= 1;
        if (this.subtitle.left <= 0) {
          this.subtitle = null;
        }
      }
      if (this.banner) {
        var b = this.banner;
        var y = R.HEIGHT / 3;
        if (Math.floor(b.left / 12) % 2 === 0 || b.text !== "WARNING") {
          if (b.text === "WARNING") {
            ctx.fillStyle = "rgba(120,0,0,0.6)";
          } else {
            ctx.fillStyle = "rgba(0,0,0,0.6)";
          }
          ctx.fillRect(0, y - 32, R.WIDTH, 64);
          ctx.fillStyle = b.color;
          ctx.fillRect(0, y - 32, R.WIDTH, 2);
          ctx.fillRect(0, y + 30, R.WIDTH, 2);
          this.text(b.text, 30, R.WIDTH / 2, y, b.color, "center", "middle");
        }
        b.left -= 1;
        if (b.left <= 0) {
          this.banner = null;
        }
      }
    }

    drawBossBar(boss, y) {
      var ctx = this.ctx;
      var x = 10;
      var w = R.WIDTH - 60;
      this.text(R.BOSS_NAMES[boss.kind], 10, x, y - 13, "#ff9696", "left");
      if (boss.rage) {
        this.text("RAGE", 10, x + w, y - 13, "#ff5050", "right");
      }
      ctx.fillStyle = "#3c141e";
      ctx.fillRect(x, y, w, 6);
      ctx.fillStyle = "#ff465a";
      ctx.fillRect(x, y, w * Math.max(boss.hp, 0) / boss.maxHp, 6);
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 1;
      ctx.strokeRect(x + 0.5, y + 0.5, w, 6);
      for (var i = 0; i < R.PHASE_THRESHOLDS.length; i++) {
        var t = R.PHASE_THRESHOLDS[i];
        ctx.beginPath();
        ctx.moveTo(x + w * t, y - 2);
        ctx.lineTo(x + w * t, y + 8);
        ctx.stroke();
      }
      if (boss.phaseIndex < 2) {           // 最後一個 phase 沒時限
        var left = Math.floor(Math.max(0, R.BOSS_PHASE_TIME - boss.phaseTimer) / R.FPS);
        this.text(("0" + left).slice(-2), 14, R.WIDTH - 8, y - 6, "#ffe696", "right");
      }
    }

    panelRow(y, label, value, color) {
      var lx = R.WIDTH + 22;
      var rx = R.WIDTH + PANEL_W - 22;
      this.text(label, 13, lx, y, "#aabeff", "left");
      if (value !== undefined && value !== null) {
        if (!color) {
          color = "#fff";
        }
        this.text(value, 15, rx, y - 1, color, "right");
      }
    }

    drawPanel(world, hud) {
      var ctx = this.ctx;
      var x0 = R.WIDTH;
      var W = PANEL_W;
      var cx = x0 + W / 2;
      var lx = x0 + 22;
      var p = world.player;
      var i;
      var bg = this.images.bg3;
      ctx.save();
      ctx.beginPath();
      ctx.rect(x0, 0, W, R.HEIGHT);
      ctx.clip();
      if (bg && bg.width) {
        for (var ty = 0; ty < R.HEIGHT; ty += 256) {
          for (var tx = x0; tx < x0 + W; tx += 256) {
            ctx.drawImage(bg, tx, ty);
          }
        }
      }
      ctx.fillStyle = "rgba(10,10,30,0.47)";
      ctx.fillRect(x0, 0, W, R.HEIGHT);
      ctx.restore();
      ctx.fillStyle = "#14141c";
      ctx.fillRect(x0, 0, 8, R.HEIGHT);
      ctx.fillStyle = "#9696aa";
      ctx.fillRect(x0 + 8, 0, 2, R.HEIGHT);
      ctx.strokeStyle = "#5a5a6e";
      ctx.lineWidth = 1;
      // null 就不畫 HI-SCORE，下面往上移
      var noHi = (hud.hiscore === null);
      var up = 0;
      if (noHi) {
        up = 30;
      }
      ctx.strokeRect(x0 + 14.5, 90.5, W - 26, 270 - up);
      var aiTop = 380 - up;
      if (hud.autopilot) {                       // 只有首頁有
        ctx.strokeRect(x0 + 14.5, aiTop + 0.5, W - 26, 186);
      }

      this.text("STAGE " + Math.min(world.stage, R.FINAL_STAGE) + " / " + R.FINAL_STAGE, 22, cx, 34, "#ffe65a");
      if (!noHi) {
        var hi = hud.hiscore;
        if (!hi) {
          hi = 0;
        }
        this.panelRow(110, "HI-SCORE", padScore(Math.max(hi, world.score)), "#fff096");
      }
      this.panelRow(140 - up, "SCORE", padScore(world.score));
      this.panelRow(190 - up, "PLAYER");
      for (i = 0; i < R.PLAYER_MAX_HP; i++) {
        var lifeAlpha = 0.25;
        if (i < p.hp) {
          lifeAlpha = 1;
        }
        this.sprite("life", lx + 102 + i * 24, 199 - up, 20, 0, lifeAlpha);
      }
      this.panelRow(220 - up, "BOMB");
      for (i = 0; i < R.PLAYER_MAX_BOMBS; i++) {
        var bombAlpha = 0.25;
        if (i < p.bombs) {
          bombAlpha = 1;
        }
        this.sprite("item3", lx + 101 + i * 24, 228 - up, 18, 0, bombAlpha);
      }
      if (p.power >= R.PLAYER_MAX_POWER) {
        this.panelRow(250 - up, "POWER", "MAX", "#ffd23c");
      } else {
        this.panelRow(250 - up, "POWER");
      }
      for (i = 0; i < R.PLAYER_MAX_POWER; i++) {
        if (i < p.power) {
          ctx.fillStyle = "#ffd23c";
        } else {
          ctx.fillStyle = "#3c3c50";
        }
        ctx.fillRect(lx + 92 + i * 22, 255 - up, 18, 8);
      }
      if (p.power > 1) {
        var left = 1 - p.powerTimer / R.POWER_DECAY_FRAMES;
        ctx.fillStyle = "#3c3c50";
        ctx.fillRect(lx + 92, 266 - up, 84, 3);
        if (left < 0.25) {
          ctx.fillStyle = "#ff5a5a";
        } else {
          ctx.fillStyle = "#ffd23c";
        }
        ctx.fillRect(lx + 92, 266 - up, 84 * left, 3);
      }
      this.panelRow(280 - up, "GRAZE", String(world.graze));
      this.panelRow(310 - up, "BOSS", R.BOSS_NAMES[R.BOSS_ORDER[Math.min(world.stage, R.FINAL_STAGE) - 1]], "#ff9696");
      if (p.shield) {
        this.text("SHIELD ON", 12, lx, 340 - up, "#78c8ff", "left");
      }
      if (hud.autopilot) {
        this.text("AUTOPILOT", 15, cx, aiTop + 20, "#50ff78");
        this.drawJoystick(cx, aiTop + 90, hud.action);
        this.drawBombLight(cx, aiTop + 142);
      }
    }

    // 中間那格是不動
    drawJoystick(cx, cy, action) {
      var ctx = this.ctx;
      var a = null;
      if (action !== null && action !== undefined) {
        a = S.Features.ACTIONS[action];
      }
      for (var gy = -1; gy <= 1; gy++) {
        for (var gx = -1; gx <= 1; gx++) {
          var on = (a !== null && a[0] === gx && a[1] === gy);
          var x = cx + gx * 30 - 13;
          var y = cy + gy * 30 - 13;
          if (on) {
            ctx.fillStyle = "#3cdc55";
            ctx.strokeStyle = "#b4ffbe";
          } else {
            ctx.fillStyle = "#282832";
            ctx.strokeStyle = "#50505f";
          }
          ctx.fillRect(x, y, 26, 26);
          ctx.lineWidth = 2;
          ctx.strokeRect(x + 1, y + 1, 24, 24);
        }
      }
    }

    drawBombLight(cx, y) {
      var ctx = this.ctx;
      var color = "#78788c";
      ctx.fillStyle = "#282832";
      ctx.strokeStyle = "#50505f";
      if (this.bombLight > 0) {
        this.bombLight -= 1;
        color = "#ffffff";
        ctx.fillStyle = "#dc3c3c";
        ctx.strokeStyle = "#ffb4b4";
      }
      ctx.fillRect(cx - 43, y, 86, 24);
      ctx.lineWidth = 2;
      ctx.strokeRect(cx - 42, y + 1, 84, 22);
      this.text("BOMB", 12, cx, y + 13, color, "center", "middle");
    }
  }

  S.Renderer = Renderer;
})(this.Shmup = this.Shmup || {});
