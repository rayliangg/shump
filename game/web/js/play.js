(function (S) {
  "use strict";
  var R = S.RULES;

  // 瀏覽器要等第一次點擊或按鍵才會出聲
  var SOUND_ROOT = "../assets/sounds/";
  // 事件 -> [檔名, 音量]
  var SFX = {
    explode: ["explosion", 0.35], hurt: ["hurt", 0.6], shield: ["shield_down", 0.6],
    bomb: ["bomb", 0.7], pickup: ["pickup", 0.35], warning: ["warning", 0.7],
    boss_down: ["stage_clear", 0.7], gameover: ["game_over", 0.7]
  };

  // 被瀏覽器擋會 reject，不管它
  function ignorePlayError() {
  }

  function startPlaying(audioElement) {
    var result = audioElement.play();
    if (result && result.catch) {
      result.catch(ignorePlayError);
    }
  }

  class GameAudio {
    constructor() {
      this.enabled = true;
      this.started = false;
      this.volleys = 0;
      this.pool = {};                  // 每種音效最多 4 個同時播
      this.music = new Audio(SOUND_ROOT + "music/orbital_colossus.mp3");
      this.music.loop = true;
      this.music.volume = 0.35;
    }

    start() {
      if (this.started || !this.enabled) {
        return;
      }
      this.started = true;
      startPlaying(this.music);
    }

    toggle() {
      this.enabled = !this.enabled;
      if (this.enabled) {
        this.started = false;
        this.start();
      } else {
        this.music.pause();
      }
      return this.enabled;
    }

    play(name, volume) {
      if (!this.enabled || !this.started) {
        return;
      }
      if (!this.pool[name]) {
        this.pool[name] = [];
      }
      var list = this.pool[name];
      var a = null;
      for (var i = 0; i < list.length; i++) {
        if (list[i].paused || list[i].ended) {
          a = list[i];
          break;
        }
      }
      if (a === null) {
        if (list.length >= 4) {
          return;
        }
        a = new Audio(SOUND_ROOT + "sfx/" + name + ".ogg");
        list.push(a);
      }
      a.volume = volume;
      a.currentTime = 0;
      startPlaying(a);
    }

    handle(events) {
      var played = {};
      for (var i = 0; i < events.length; i++) {
        var name = events[i][0];
        var value = events[i][3];
        if (name === "shoot") {
          this.volleys += 1;
          if (this.volleys % 3 === 0) {
            this.play("shoot", 0.12);
          }
        } else if (name === "pickup" && value === 2) {
          this.play("shield_up", 0.5);
        } else if (SFX[name] && !played[name]) {
          played[name] = true;
          this.play(SFX[name][0], SFX[name][1]);
        }
      }
    }
  }

  function readBest() {
    try {
      var text = localStorage.getItem("shmup.best");
      if (!text) {
        return 0;
      }
      var value = parseInt(text, 10);
      if (!value) {
        return 0;
      }
      return value;
    } catch (e) {
      return 0;
    }
  }

  function writeBest(v) {
    try {
      localStorage.setItem("shmup.best", String(v));
    } catch (e) {
      // 無痕模式可能存不了
    }
  }

  var STEP_MS = 1000 / R.FPS;

  function byId(id) {
    return document.getElementById(id);
  }

  var canvas = byId("game");
  var renderer = new S.Renderer(canvas);
  var hud = new S.Hud(byId("hud"), { full: true });
  var audio = new GameAudio();
  var world = new S.World(Date.now() % 100000);

  var state = {
    scene: "title",
    keys: {},
    touchX: 0,
    touchY: 0,
    bomb: false,
    best: readBest()
  };

  function toggleSound() {
    var button = byId("btn-mute");
    if (audio.toggle()) {
      button.textContent = "Mute";
    } else {
      button.textContent = "Unmute";
    }
  }

  // 標題、暫停、結束共用同一個 overlay
  function showOverlay(title, detail, mainLabel, canRestart) {
    byId("overlay-title").textContent = title;
    byId("overlay-detail").textContent = detail;
    byId("btn-main").textContent = mainLabel;
    byId("btn-restart").hidden = !canRestart;
    byId("overlay").hidden = false;
    byId("announce").textContent = title + ". " + detail;
  }

  function setScene(scene) {
    state.scene = scene;
    document.querySelector(".play").classList.toggle("playing", scene === "playing");
    byId("btn-pause").disabled = (scene !== "playing" && scene !== "paused");
    byId("btn-pause").textContent = "Pause";
    if (scene === "playing") {
      byId("overlay").hidden = true;
      byId("announce").textContent = "";
      canvas.focus({ preventScroll: true });
      canvas.scrollIntoView({ block: "nearest" });
    } else if (scene === "paused") {
      byId("btn-pause").textContent = "Resume";
      showOverlay("Paused", "Stage " + world.stage + ", score " + world.score.toLocaleString("en-US"), "Resume", true);
    }
  }

  function togglePause() {
    if (state.scene === "playing") {
      setScene("paused");
    } else if (state.scene === "paused") {
      setScene("playing");
    }
  }

  function endGame() {
    var detail = "Reached stage " + world.stage + " with " + world.score.toLocaleString("en-US") + " points.";
    if (world.score > state.best) {
      state.best = world.score;
      writeBest(state.best);
      detail += " New best!";
    }
    setScene("over");
    if (world.cleared) {
      showOverlay("All clear!", detail, "Play again", false);
    } else {
      showOverlay("Game over", detail, "Play again", false);
    }
  }

  function onMainClick() {
    audio.start();
    if (state.scene === "paused") {
      setScene("playing");
    } else {
      newGame();
    }
  }

  // 玩到一半按的，focus 要還給 canvas
  function onMuteClick() {
    toggleSound();
    if (state.scene === "playing") {
      canvas.focus({ preventScroll: true });
    }
  }

  // 中間這塊不動
  var PAD_DEAD_ZONE = 0.3;

  function padAxis(offset, size) {
    var v = offset / size * 2 - 1;
    if (v > PAD_DEAD_ZONE) {
      return 1;
    }
    if (v < -PAD_DEAD_ZONE) {
      return -1;
    }
    return 0;
  }

  function movePad(x, y) {
    state.touchX = x;
    state.touchY = y;
    byId("pad-knob").style.transform = "translate(" + x * 60 + "%," + y * 60 + "%)";
  }

  function onPadMove(e) {
    if (!e.currentTarget.hasPointerCapture(e.pointerId)) {
      return;
    }
    var box = e.currentTarget.getBoundingClientRect();
    movePad(padAxis(e.clientX - box.left, box.width), padAxis(e.clientY - box.top, box.height));
  }

  function onPadDown(e) {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    onPadMove(e);
  }

  function onPadUp() {
    movePad(0, 0);
  }

  function dropBomb() {
    if (state.scene === "playing") {
      state.bomb = true;
    }
  }

  function onBombDown(e) {
    e.preventDefault();
    dropBomb();
  }

  function initPanel() {
    byId("btn-main").onclick = onMainClick;
    byId("btn-restart").onclick = newGame;
    byId("btn-pause").onclick = togglePause;
    byId("btn-mute").onclick = onMuteClick;
    var pad = byId("pad");
    pad.addEventListener("pointerdown", onPadDown);
    pad.addEventListener("pointermove", onPadMove);
    pad.addEventListener("lostpointercapture", onPadUp);
    byId("btn-bomb").addEventListener("pointerdown", onBombDown);
  }

  function newGame() {
    world.reset(Math.floor(Math.random() * 1e9));
    renderer.reset();
    state.bomb = false;
    setScene("playing");
    audio.start();
  }

  function keyDown(code1, code2) {
    if (state.keys[code1] || state.keys[code2]) {
      return 1;
    }
    return 0;
  }

  function stepOnce() {
    var dx = state.touchX || keyDown("ArrowRight", "KeyD") - keyDown("ArrowLeft", "KeyA");
    var dy = state.touchY || keyDown("ArrowDown", "KeyS") - keyDown("ArrowUp", "KeyW");
    var bomb = state.bomb;
    state.bomb = false;
    world.step(dx, dy, bomb);
    audio.handle(world.events);
    renderer.handleEvents(world.events);
    if (world.done) {
      endGame();
    }
  }

  function draw() {
    renderer.draw(world);
    hud.update(world, { best: Math.max(state.best, world.score) });
  }

  // 玩的時候擋掉捲動和切換焦點
  var BLOCKED_KEYS = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space", "Tab"];

  function onKeyDown(e) {
    // Cmd+M 這種是系統快速鍵
    if (e.metaKey || e.ctrlKey || e.altKey) {
      return;
    }
    state.keys[e.code] = true;
    if (state.scene === "playing" && BLOCKED_KEYS.indexOf(e.code) >= 0) {
      e.preventDefault();
    }
    // 按住 X 會一直送 keydown，炸彈一下就放完
    if (e.repeat) {
      return;
    }
    // 按鈕自己會處理 Enter 和 Space
    var onControl = (e.target.closest && e.target.closest("button, a") !== null);
    var startKey = ((e.code === "Enter" || e.code === "Space") && !onControl);
    if (startKey && state.scene !== "playing") {
      e.preventDefault();
      onMainClick();
    } else if (e.code === "KeyM") {
      toggleSound();
    } else if (e.code === "KeyP") {
      togglePause();
    } else if (e.code === "KeyX") {
      dropBomb();
    }
  }

  function onKeyUp(e) {
    // macOS 按著 Cmd 時可能收不到其他鍵的 keyup
    if (e.key === "Meta") {
      state.keys = {};
      return;
    }
    state.keys[e.code] = false;
  }

  // 切走就收不到 keyup，當作全部放開
  function onBlur() {
    state.keys = {};
  }

  window.addEventListener("keydown", onKeyDown);
  window.addEventListener("keyup", onKeyUp);
  window.addEventListener("blur", onBlur);

  var lastTime = 0;
  var acc = 0;

  function frame(now) {
    if (!lastTime) {
      lastTime = now;
    }
    acc += Math.min(now - lastTime, 250);
    lastTime = now;
    while (acc >= STEP_MS) {
      acc -= STEP_MS;
      if (state.scene === "playing") {
        stepOnce();
      }
    }
    if (state.scene !== "paused") {
      draw();
    }
    requestAnimationFrame(frame);
  }

  function imagesLoaded() {
    requestAnimationFrame(frame);
  }

  initPanel();
  renderer.load(imagesLoaded);
})(this.Shmup = this.Shmup || {});
