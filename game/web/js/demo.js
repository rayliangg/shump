// 首頁，四個 model 玩同一個 seed，都玩完就換下一個
(function (S) {
  "use strict";
  var R = S.RULES;
  var F = S.Features;
  var FRAME_SKIP = 2;                       // 跟訓練一樣
  var STEP_MS = 1000 / R.FPS;
  var WANTED = ["ep100", "ep500", "ep2000", "ep5000"];
  var NEXT_GAME_FRAMES = 3 * R.FPS;

  function byId(id) {
    return document.getElementById(id);
  }

  function newSeed() {
    return Math.floor(Math.random() * 1e9);
  }

  function findEntry(id) {
    var list = [];
    if (S.MODEL_LIST) {
      list = S.MODEL_LIST;
    }
    for (var i = 0; i < list.length; i++) {
      if (list[i].id === id) {
        return list[i];
      }
    }
    return { id: id, label: "Episode " + id.replace("ep", ""), missing: true };
  }

  var seed = newSeed();
  var speed = 1;
  var running = true;
  var allDoneTimer = 0;

  var panels = [];
  for (var n = 0; n < WANTED.length; n++) {
    var entry = findEntry(WANTED[n]);
    var box = document.createElement("div");
    box.className = "agent";
    box.innerHTML = '<div class="agent-head"><b>' + entry.label + '</b><span id="st' + n + '"></span></div>' +
                    '<canvas width="760" height="720"></canvas>' +
                    '<div class="agent-foot" id="ft' + n + '"></div>';
    byId("grid").appendChild(box);
    var canvas = box.querySelector("canvas");
    panels.push({
      entry: entry,
      renderer: new S.Renderer(canvas),
      world: new S.World(seed),
      policy: null,
      problem: "",
      action: 0,
      obs: new Float64Array(F.OBS_DIM),
      end: ""
    });
  }

  function describe(p) {
    var ev = p.entry.eval;
    if (p.entry.missing) {
      return "Model not found (not in game/web/model/)";
    }
    if (p.problem) {
      return p.problem;
    }
    if (!p.policy) {
      return "Loading...";
    }
    if (!ev) {
      return "";
    }
    return "Clear rate: " + Math.round(ev.clears / ev.episodes * 100) + "% (" + ev.episodes + " games)";
  }

  function restart(newSeed) {
    seed = newSeed;
    allDoneTimer = 0;
    byId("seed").textContent = seed;
    for (var i = 0; i < panels.length; i++) {
      var p = panels[i];
      p.world.reset(seed);
      p.renderer.reset();
      p.action = 0;
      p.end = "";
    }
  }

  function endText(w) {
    if (w.cleared) {
      return "ALL CLEAR!";
    }
    return "GAME OVER";
  }

  function stepPanel(p) {
    var w = p.world;
    if (!p.policy || w.done) {
      return;
    }
    var firstFrame = (w.frame % FRAME_SKIP === 0);
    if (firstFrame) {
      F.observe(w, p.obs);
      p.action = p.policy.sample(p.obs);
    }
    var a = F.ACTIONS[p.action];
    var bomb = (a[2] === 1 && firstFrame);
    w.step(a[0], a[1], bomb);
    p.renderer.handleEvents(w.events);
    if (w.done) {
      p.end = endText(w);
    }
  }

  // 沒載到 model 的不算
  function allDone() {
    var playing = 0;
    for (var i = 0; i < panels.length; i++) {
      if (panels[i].policy) {
        playing += 1;
        if (!panels[i].world.done) {
          return false;
        }
      }
    }
    return playing > 0;
  }

  function drawPanel(p, i) {
    var w = p.world;
    var action = null;
    if (p.policy && !w.done) {
      action = p.action;
    }
    var hud = {
      hiscore: null,
      autopilot: (p.policy !== null),
      action: action
    };
    p.renderer.draw(w, hud);
    if (p.end) {
      var color = "#ff5a5a";
      if (w.cleared) {
        color = "#ffe65a";
      }
      p.renderer.text(p.end, 38, R.WIDTH / 2, R.HEIGHT / 2, color, "center", "middle");
    }
    if (!p.policy) {
      var waitText = "LOADING";
      if (p.entry.missing) {
        waitText = "NO MODEL";
      } else if (p.problem) {
        waitText = "OLD MODEL";
      }
      p.renderer.text(waitText, 24, R.WIDTH / 2, R.HEIGHT / 2, "#888", "center", "middle");
    }
    var secs = (w.frame / R.FPS).toFixed(1);
    var status = secs + " s · " + w.score + " pts · stage " + w.stage;
    if (p.end) {
      status += " · " + p.end;
    }
    byId("st" + i).textContent = status;
    byId("ft" + i).textContent = describe(p);
  }

  // 120Hz 的螢幕也不會變快
  var lastTime = 0;
  var acc = 0;

  function frame(now) {
    var i;
    if (!lastTime) {
      lastTime = now;
    }
    acc += Math.min(now - lastTime, 250);
    lastTime = now;
    while (acc >= STEP_MS) {
      acc -= STEP_MS;
      if (running) {
        for (var k = 0; k < speed; k++) {
          for (i = 0; i < panels.length; i++) {
            stepPanel(panels[i]);
          }
        }
        if (allDone()) {
          allDoneTimer += 1;
          if (allDoneTimer > NEXT_GAME_FRAMES) {
            restart(newSeed());
          }
        }
      }
    }
    for (i = 0; i < panels.length; i++) {
      drawPanel(panels[i], i);
    }
    requestAnimationFrame(frame);
  }

  function onRestartClick() {
    restart(newSeed());
  }

  function onPauseClick() {
    running = !running;
    if (running) {
      byId("btn-pause").textContent = "Pause";
    } else {
      byId("btn-pause").textContent = "Resume";
    }
  }

  function onSpeedClick(event) {
    var clicked = event.currentTarget;
    speed = Number(clicked.getAttribute("data-speed"));
    var buttons = document.querySelectorAll("[data-speed]");
    for (var i = 0; i < buttons.length; i++) {
      if (buttons[i] === clicked) {
        buttons[i].classList.add("on");
      } else {
        buttons[i].classList.remove("on");
      }
    }
  }

  byId("btn-restart").onclick = onRestartClick;
  byId("btn-pause").onclick = onPauseClick;
  var speedButtons = document.querySelectorAll("[data-speed]");
  for (var b = 0; b < speedButtons.length; b++) {
    speedButtons[b].onclick = onSpeedClick;
  }

  function modelLoaded(policy, loadedEntry) {
    var problem = "";
    if (!policy) {
      if (S.MODELS_DATA && S.MODELS_DATA[loadedEntry.id]) {
        // 有載到，但是是舊的 model
        problem = "This model was trained for an older version of the game. Retrain it and export it again.";
      } else {
        problem = "Could not load game/web/model/" + loadedEntry.file + ".";
      }
    }
    for (var i = 0; i < panels.length; i++) {
      if (panels[i].entry === loadedEntry) {
        panels[i].policy = policy;
        panels[i].problem = problem;
      }
    }
  }

  var waiting = panels.length;
  function imagesLoaded() {
    waiting -= 1;
    if (waiting === 0) {
      requestAnimationFrame(frame);
    }
  }

  for (var m = 0; m < panels.length; m++) {
    if (!panels[m].entry.missing) {
      S.loadModel(panels[m].entry, modelLoaded);
    }
  }
  restart(seed);
  for (var r = 0; r < panels.length; r++) {
    panels[r].renderer.load(imagesLoaded);
  }
})(this.Shmup = this.Shmup || {});
