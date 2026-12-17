// 分數、血量那些，兩頁共用
(function (S) {
  "use strict";
  var R = S.RULES;

  function repeat(html, count) {
    var out = "";
    for (var i = 0; i < count; i++) {
      out += html;
    }
    return out;
  }

  function row(name, label, value) {
    return '<div class="hud-row hud-' + name + '"><span>' + label + '</span>' + value + '</div>';
  }

  function pips(name, count) {
    return '<span class="pips" role="img" data-pips="' + name + '">' + repeat("<i></i>", count) + '</span>';
  }

  function formatTime(seconds) {
    var s = Math.floor(seconds);
    return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2);
  }

  class Hud {
    // options：full = 加上分數和賽道，stick = AI 的搖桿
    constructor(root, options) {
      var html = "";
      if (options.full) {
        html = '<div class="hud-score"><span>Score</span><b data-text="score">0</b></div>' +
               row("best", "Best", '<b data-text="best">0</b>') +
               '<div class="hud-stage"><div class="hud-row"><b data-text="stage"></b>' +
               '<span>Boss: <em data-text="boss"></em></span></div><div class="lane"></div></div>';
      }
      html += '<div class="hud-rows">' +
              row("hp", "HP", pips("hp", R.PLAYER_MAX_HP)) +
              row("bombs", "Bombs", pips("bombs", R.PLAYER_MAX_BOMBS)) +
              row("power", "Power", '<span class="power">' + pips("power", R.PLAYER_MAX_POWER) +
                                    '<span class="decay"><i></i></span></span>');
      if (options.full) {
        html += row("graze", "Graze", '<b data-text="graze">0</b>');
      }
      html += '</div>';
      if (options.stick) {
        html += '<div class="stick" aria-hidden="true"><span>AI input</span>' +
                '<div class="stick-grid">' + repeat("<i></i>", 9) + '</div>' +
                '<div class="stick-bomb">Bomb</div></div>';
      }
      root.innerHTML = html;
      this.root = root;
      this.shown = {};                 // 上次的值，沒變就不動 DOM
      this.track = null;
      if (options.full) {
        this.track = new S.Track(root.querySelector(".lane"));
      }
      this.decay = root.querySelector(".decay i");
      this.stick = root.querySelectorAll(".stick-grid i");
      this.stickBomb = root.querySelector(".stick-bomb");
    }

    changed(name, value) {
      if (this.shown[name] === value) {
        return false;
      }
      this.shown[name] = value;
      return true;
    }

    setText(name, value) {
      if (this.changed(name, value)) {
        this.root.querySelector('[data-text="' + name + '"]').textContent = value;
      }
    }

    setPips(name, label, count) {
      if (!this.changed(name, label + count)) {
        return;
      }
      var box = this.root.querySelector('[data-pips="' + name + '"]');
      for (var i = 0; i < box.children.length; i++) {
        box.children[i].classList.toggle("on", i < count);
      }
      box.setAttribute("aria-label", label + " " + count + " of " + box.children.length);
    }

    update(world, extra) {
      var p = world.player;
      if (this.track) {
        var stage = Math.min(world.stage, R.FINAL_STAGE);
        this.setText("score", world.score.toLocaleString("en-US"));
        this.setText("best", extra.best.toLocaleString("en-US"));
        this.setText("stage", "Stage " + stage);
        this.setText("boss", R.BOSS_NAMES[R.BOSS_ORDER[stage - 1]]);
        this.setText("graze", String(world.graze));
        this.track.update(world);
      }
      this.setPips("hp", p.shield ? "Shield on, HP" : "HP", Math.max(p.hp, 0));
      this.setPips("bombs", "Bombs", p.bombs);
      this.setPips("power", "Power", p.power);

      // 離掉一級火力還剩幾 %
      var left = 0;
      if (p.power > 1) {
        left = Math.round((1 - p.powerTimer / R.POWER_DECAY_FRAMES) * 100);
      }
      if (this.changed("decay", left)) {
        this.decay.style.transform = "scaleX(" + left / 100 + ")";
        this.decay.classList.toggle("low", left < 25);
      }
      if (this.changed("shield", Boolean(p.shield))) {
        this.root.classList.toggle("shielded", Boolean(p.shield));
      }
      if (this.stickBomb) {
        this.updateStick(extra);
      }
    }

    // 中間那格是不動
    updateStick(extra) {
      var cell = -1;
      if (extra.action !== null) {
        var a = S.Features.ACTIONS[extra.action];
        cell = (a[1] + 1) * 3 + a[0] + 1;
      }
      if (this.changed("stick", cell)) {
        for (var i = 0; i < this.stick.length; i++) {
          this.stick[i].classList.toggle("on", i === cell);
        }
      }
      if (this.changed("bombLit", extra.bombLit)) {
        this.stickBomb.classList.toggle("on", extra.bombLit);
      }
    }
  }

  S.Hud = Hud;
  S.formatTime = formatTime;
})(this.Shmup = this.Shmup || {});
