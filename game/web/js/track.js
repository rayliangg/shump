// 五關的賽道，船跑到哪就是打到哪，兩頁共用
(function (S) {
  "use strict";
  var R = S.RULES;
  var BOSS_PART = 0.2;                      // 每關最後一段是 boss

  // 0 到 1，boss 那段看血量
  function progress(world) {
    if (world.cleared) {
      return 1;
    }
    var part = Math.min(world.stageFrame / R.BOSS_TIME, 1) * (1 - BOSS_PART);
    if (world.director.state === S.Director.BOSS_FIGHT) {
      var kind = R.BOSS_ORDER[Math.min(world.stage, R.FINAL_STAGE) - 1];
      var left = 0;
      for (var i = 0; i < world.enemies.length; i++) {
        var e = world.enemies[i];
        if (e.isBoss && e.alive) {
          left += Math.max(e.hp, 0) / e.maxHp;
        }
      }
      part += BOSS_PART * (1 - Math.min(left / (R.BOSS_COUNT[kind] || 1), 1));
    }
    return (world.stage - 1 + part) / R.FINAL_STAGE;
  }

  class Track {
    constructor(root) {
      var html = "";
      for (var i = 0; i < R.FINAL_STAGE; i++) {
        html += '<i class="leg"></i>';
      }
      root.innerHTML = html + '<i class="trail"></i>' +
                       '<span class="runner"><img src="../assets/images/player/ship.png" alt=""></span>';
      root.setAttribute("role", "img");
      this.root = root;
      this.trail = root.querySelector(".trail");
      this.runner = root.querySelector(".runner");
      this.shown = -1;
      this.label = "";
    }

    update(world) {
      var at = Math.round(progress(world) * 1000) / 1000;
      if (at !== this.shown) {
        this.shown = at;
        this.trail.style.transform = "scaleX(" + at + ")";
        this.runner.style.transform = "translateX(" + at * 100 + "%)";
      }
      var label = "Stage " + Math.min(world.stage, R.FINAL_STAGE) + " of " + R.FINAL_STAGE;
      if (world.cleared) {
        label = "Finished";
      } else if (world.done) {
        label += ", out";
      }
      if (label !== this.label) {
        this.label = label;
        this.root.setAttribute("aria-label", label);
        this.root.classList.toggle("out", world.done && !world.cleared);
      }
    }
  }

  S.Track = Track;
})(this.Shmup = this.Shmup || {});
