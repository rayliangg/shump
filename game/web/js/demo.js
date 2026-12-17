// 首頁，四個 model 玩同一個 seed，都玩完就換下一個
(function (S) {
  "use strict";
  var R = S.RULES;
  var F = S.Features;
  var FRAME_SKIP = 2;                       // 跟訓練一樣
  var STEP_MS = 1000 / R.FPS;
  var WANTED = ["ep100", "ep500", "ep2000", "ep5000"];
  var NEXT_GAME_FRAMES = 8 * R.FPS;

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

  // 500 場測試的過關率，不是這一場的
  function skillHtml(entry) {
    var ev = entry.eval;
    if (!ev) {
      return "";
    }
    if (ev.clears === 0) {
      return "Never beats all " + R.FINAL_STAGE + " stages";
    }
    var percent = Number((ev.clears / ev.episodes * 100).toFixed(1));
    return "Beats all " + R.FINAL_STAGE + " stages in <b>" + percent + "%</b> of tests";
  }

  var seed = newSeed();
  var speed = 1;
  // 有開「減少動態效果」就先暫停
  var running = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var needsDraw = true;                     // 暫停時要不要補畫一次
  var allDoneTimer = 0;
  var loading = 0;                          // 還在載入的 model 數

  var panels = [];
  for (var n = 0; n < WANTED.length; n++) {
    var entry = findEntry(WANTED[n]);
    var line = document.createElement("div");
    line.className = "board-row team-" + entry.id;
    line.innerHTML = '<button class="plate" aria-describedby="skill-' + entry.id + '">' + entry.label + '</button>' +
                     '<p class="board-skill" id="skill-' + entry.id + '">' + skillHtml(entry) + '</p>' +
                     '<div class="board-live"><div class="lane" aria-hidden="true"></div><span class="board-now"></span></div>';
    byId("board").appendChild(line);

    var box = document.createElement("article");
    box.className = "agent team-" + entry.id;
    box.innerHTML = '<header class="agent-head"><h2 class="plate">' + entry.label + '</h2>' +
                    '<span class="agent-score"><span class="sr-only">Score </span><b></b></span></header>' +
                    '<div class="screen">' +
                    '<canvas width="' + R.WIDTH + '" height="' + R.HEIGHT + '" role="img" aria-label="' + entry.label + ' playing"></canvas>' +
                    '<div class="screen-note" hidden><strong></strong><span></span></div>' +
                    '</div>' +
                    '<div class="hud"></div>';
    byId("grid").appendChild(box);
    panels.push({
      entry: entry,
      line: line,
      box: box,
      track: new S.Track(line.querySelector(".lane")),
      renderer: new S.Renderer(box.querySelector("canvas"), true),
      hud: new S.Hud(box.querySelector(".hud"), { stick: true }),
      now: line.querySelector(".board-now"),
      score: box.querySelector(".agent-score b"),
      note: box.querySelector(".screen-note"),
      world: new S.World(seed),
      policy: null,
      problem: "",
      action: 0,
      obs: new Float64Array(F.OBS_DIM),
      end: ""
    });
  }

  // 選中的放大，其他三個縮在旁邊
  function pick(index) {
    for (var i = 0; i < panels.length; i++) {
      var on = (i === index);
      panels[i].line.classList.toggle("picked", on);
      panels[i].box.classList.toggle("picked", on);
      panels[i].line.querySelector("button").setAttribute("aria-pressed", String(on));
      panels[i].renderer.small = !on;
    }
    needsDraw = true;
  }

  function restart(newSeed) {
    seed = newSeed;
    allDoneTimer = 0;
    needsDraw = true;
    byId("seed").textContent = seed;
    setText(byId("btn-restart"), "New game");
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
      return "All clear!";
    }
    return "Game over";
  }

  function endDetail(w) {
    var time = S.formatTime(w.frame / R.FPS);
    if (w.cleared) {
      return "Beat all " + R.FINAL_STAGE + " stages in " + time;
    }
    if (w.director.state === S.Director.BOSS_FIGHT) {
      return "Lost to the stage " + w.stage + " boss at " + time;
    }
    return "Lost in stage " + w.stage + " at " + time;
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
      byId("announce").textContent = p.entry.label + ": " + p.end + " " + endDetail(w) + ", score " + w.score;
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

  function showNote(p, title, detail, kind) {
    var key = title + "|" + detail;
    if (p.noteKey === key) {
      return;
    }
    p.noteKey = key;
    p.note.hidden = (title === "");
    p.note.className = "screen-note " + kind;
    p.note.querySelector("strong").textContent = title;
    p.note.querySelector("span").textContent = detail;
  }

  function updateNote(p) {
    if (p.entry.missing) {
      showNote(p, "No model", "Not found in game/web/model/", "");
    } else if (p.problem) {
      showNote(p, "Model not loaded", p.problem, "");
    } else if (!p.policy) {
      showNote(p, "Loading model", "", "");
    } else if (loading > 0) {
      showNote(p, "Ready", "Waiting for the other models", "");
    } else if (p.end) {
      var kind = "lost";
      if (p.world.cleared) {
        kind = "won";
      }
      showNote(p, p.end, endDetail(p.world), kind);
    } else {
      showNote(p, "", "", "");
    }
  }

  function setText(node, text) {
    if (node.textContent !== text) {
      node.textContent = text;
    }
  }

  function stageText(w) {
    if (w.cleared) {
      return "All clear";
    }
    if (w.done) {
      return "Out, stage " + w.stage;
    }
    return "Stage " + w.stage + " of " + R.FINAL_STAGE;
  }

  function drawPanel(p) {
    var w = p.world;
    var action = null;
    if (p.policy && loading === 0 && !w.done) {
      action = p.action;
    }
    p.renderer.draw(w);
    p.hud.update(w, { action: action, bombLit: p.renderer.bombLight > 0 });
    updateNote(p);
    p.track.update(w);
    setText(p.now, stageText(w));
    setText(p.score, w.score.toLocaleString("en-US"));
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
      if (running && loading === 0) {
        for (var k = 0; k < speed; k++) {
          for (i = 0; i < panels.length; i++) {
            stepPanel(panels[i]);
          }
        }
        if (allDone()) {
          allDoneTimer += 1;
          setText(byId("btn-restart"), "Next in " + Math.ceil((NEXT_GAME_FRAMES - allDoneTimer) / R.FPS));
          if (allDoneTimer >= NEXT_GAME_FRAMES) {
            restart(newSeed());
          }
        }
      }
    }
    if (running || needsDraw) {
      needsDraw = false;
      for (i = 0; i < panels.length; i++) {
        drawPanel(panels[i]);
      }
    }
    requestAnimationFrame(frame);
  }

  function onRestartClick() {
    restart(newSeed());
  }

  function showRunning() {
    if (running) {
      byId("btn-pause").textContent = "Pause";
    } else {
      byId("btn-pause").textContent = "Resume";
    }
  }

  function onPauseClick() {
    running = !running;
    showRunning();
  }

  function onSpeedClick(event) {
    var clicked = event.currentTarget;
    speed = Number(clicked.getAttribute("data-speed"));
    var buttons = document.querySelectorAll("[data-speed]");
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute("aria-pressed", String(buttons[i] === clicked));
    }
  }

  for (let k = 0; k < panels.length; k++) {
    var choose = function () {
      pick(k);
    };
    panels[k].line.querySelector("button").onclick = choose;
    panels[k].box.onclick = choose;
  }
  pick(panels.length - 1);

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
        // 有載到，但輸入或 action 數量對不上
        problem = "It does not fit this version of the game. Retrain it and export it again.";
      } else {
        problem = "Could not load game/web/model/" + loadedEntry.file + ".";
      }
    }
    if (problem) {
      byId("announce").textContent = loadedEntry.label + ": model not loaded";
    }
    for (var i = 0; i < panels.length; i++) {
      if (panels[i].entry === loadedEntry) {
        panels[i].policy = policy;
        panels[i].problem = problem;
        // 載好的號碼牌才上色
        panels[i].line.classList.toggle("ready", policy !== null);
        panels[i].box.classList.toggle("ready", policy !== null);
      }
    }
    loading -= 1;
    needsDraw = true;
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
      loading += 1;
      S.loadModel(panels[m].entry, modelLoaded);
    }
  }
  // 暫停時字型晚到，要補畫
  document.fonts.load("900 44px Nunito").then(function () {
    needsDraw = true;
  }, function () {
  });
  restart(seed);
  showRunning();
  for (var r = 0; r < panels.length; r++) {
    panels[r].renderer.load(imagesLoaded);
  }
})(this.Shmup = this.Shmup || {});
