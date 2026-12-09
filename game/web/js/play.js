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

  var canvas = document.getElementById("game");
  var renderer = new S.Renderer(canvas);
  var audio = new GameAudio();
  var world = new S.World(Date.now() % 100000);

  var state = {
    scene: "title",
    keys: {},
    bomb: false,
    best: readBest()
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function toggleSound() {
    var muted = !audio.toggle();
    var button = byId("btn-mute");
    if (muted) {
      button.textContent = "Muted";
      button.classList.add("on");
    } else {
      button.textContent = "Sound on";
      button.classList.remove("on");
    }
  }

  // 按完 focus 還給 canvas
  function onPlayClick() {
    newGame();
    canvas.focus();
  }

  function onMuteClick() {
    toggleSound();
    canvas.focus();
  }

  function initPanel() {
    byId("btn-play").onclick = onPlayClick;
    byId("btn-mute").onclick = onMuteClick;
  }

  function newGame() {
    world.reset(Math.floor(Math.random() * 1e9));
    renderer.reset();
    state.scene = "playing";
    audio.start();
  }

  function keyDown(code1, code2) {
    if (state.keys[code1] || state.keys[code2]) {
      return 1;
    }
    return 0;
  }

  function stepOnce() {
    var dx = keyDown("ArrowRight", "KeyD") - keyDown("ArrowLeft", "KeyA");
    var dy = keyDown("ArrowDown", "KeyS") - keyDown("ArrowUp", "KeyW");
    var bomb = state.bomb;
    state.bomb = false;
    world.step(dx, dy, bomb);
    audio.handle(world.events);
    renderer.handleEvents(world.events);
    if (world.done) {
      state.scene = "over";
      if (world.score > state.best) {
        state.best = world.score;
        writeBest(state.best);
      }
    }
  }

  function hud() {
    return { hiscore: state.best };
  }

  function drawTitle() {
    var ctx = renderer.ctx;
    renderer.draw(world, hud());
    ctx.fillStyle = "rgba(10,8,30,0.6)";
    ctx.fillRect(0, 0, R.WIDTH, R.HEIGHT);
    renderer.text(R.FINAL_STAGE + " STAGES", 30, R.WIDTH / 2, 230, "#ffe65a", "center", "middle");
    renderer.text("ENTER  play", 18, R.WIDTH / 2, 320, "#fff", "center", "middle");
  }

  function draw() {
    if (state.scene === "title") {
      drawTitle();
      return;
    }
    renderer.draw(world, hud());
    if (state.scene === "paused") {
      renderer.text("PAUSED", 34, R.WIDTH / 2, R.HEIGHT / 2, "#fff", "center", "middle");
    } else if (state.scene === "over") {
      var title;
      if (world.cleared) {
        title = "ALL CLEAR!";
      } else {
        title = "GAME OVER";
      }
      var color = "#ff5a5a";
      if (world.cleared) {
        color = "#ffe65a";
      }
      renderer.text(title, 38, R.WIDTH / 2, R.HEIGHT / 2 - 40, color, "center", "middle");
      renderer.text("SCORE " + world.score, 18, R.WIDTH / 2, R.HEIGHT / 2 + 10, "#fff", "center", "middle");
      renderer.text("ENTER  retry", 14, R.WIDTH / 2, R.HEIGHT / 2 + 80, "#fff", "center", "middle");
    }
  }

  // 擋掉捲動和切換焦點
  var BLOCKED_KEYS = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space", "Tab"];

  function onKeyDown(e) {
    state.keys[e.code] = true;
    if (BLOCKED_KEYS.indexOf(e.code) >= 0) {
      e.preventDefault();
    }
    // 按住 X 會一直送 keydown，炸彈一下就放完
    if (e.repeat) {
      return;
    }
    audio.start();
    var startKey = (e.code === "Enter" || e.code === "Space");
    if (e.code === "KeyM") {
      toggleSound();
    } else if (state.scene === "title" && startKey) {
      newGame();
    } else if (state.scene === "over" && startKey) {
      newGame();
    } else if (e.code === "KeyP" && (state.scene === "playing" || state.scene === "paused")) {
      if (state.scene === "playing") {
        state.scene = "paused";
      } else {
        state.scene = "playing";
      }
    } else if (e.code === "KeyX" && state.scene === "playing") {
      state.bomb = true;
    }
  }

  function onKeyUp(e) {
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
    draw();
    requestAnimationFrame(frame);
  }

  function imagesLoaded() {
    requestAnimationFrame(frame);
  }

  initPanel();
  renderer.load(imagesLoaded);
})(this.Shmup = this.Shmup || {});
