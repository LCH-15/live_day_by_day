(function () {
  "use strict";

  const D = window.POPE_DAY;
  if (!D || !D.frames) {
    document.body.innerHTML = "<p style='padding:2rem'>没有找到 town/day.js。先运行 python3 scripts/simulate_pope_day.py。</p>";
    return;
  }

  const $ = (id) => document.getElementById(id);
  const DURATION = D.day.duration_minutes;
  const FRAMES = D.frames;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const params = new URLSearchParams(window.location.search);

  const stateLabels = {
    idle: "日常",
    rest: "休息",
    solitude: "独处",
    prepare: "准备",
    walk: "巡唱",
    gather: "小聚",
    sleep: "睡眠",
  };

  const END_BEAT = {
    title: "新的一天",
    state: "idle",
    place: "家 · 卧室",
    summary: "窗外的霜化了。他还会再下楼，生火，写歌。",
    thought: "明天又是新的一天。",
    bubble: "",
  };

  const town = $("town");
  const pope = document.getElementById("pope");
  const carrier = $("popeCarrier");
  const bubble = $("bubble");
  const scrubber = $("scrubber");
  const playButton = $("playButton");
  const playSymbol = $("playSymbol");
  const playLabel = $("playLabel");
  const reportDialog = $("reportDialog");

  const state = {
    t: 0,
    playing: !reducedMotion,
    speed: 1,
    reportTimer: null,
  };

  let lastPopeKey = "";
  let lastMinuteKey = "";
  let lastRenderedBeat = -1;
  let lastLiveText = "";
  let reportOpenedForEnd = false;
  let lastVisibleJournalCount = -1;
  let lastScheduleIndex = -2;

  function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
  }

  function fmt(n) {
    const rounded = Math.round(Number(n) * 10) / 10;
    return Number.isInteger(rounded) ? String(rounded) : String(rounded);
  }

  function signed(n) {
    if (n > 0) return "+" + fmt(n);
    if (n < 0) return "−" + fmt(Math.abs(n));
    return "±0";
  }

  function clockText(t) {
    const total = (360 + Math.floor(t)) % 1440;
    return String(Math.floor(total / 60)).padStart(2, "0") + ":" + String(total % 60).padStart(2, "0");
  }

  function dayNumber(t) {
    return t >= 1080 ? 2 : 1;
  }

  function phaseAt(t) {
    if (t >= DURATION) return "dawn";
    if (t < 120) return "dawn";
    if (t < 600) return "day";
    if (t < 690) return "golden";
    if (t < 810) return "dusk";
    return "night";
  }

  const phaseWords = {
    dawn: "清晨",
    day: "白天",
    golden: "午后",
    dusk: "黄昏",
    night: "夜晚",
  };

  function getFrame(t) {
    const i = clamp(Math.floor(t), 0, DURATION);
    const a = FRAMES[i];
    const b = FRAMES[Math.min(DURATION, i + 1)] || a;
    const r = i >= DURATION ? 0 : t - i;
    return {
      i: i,
      x: a.x + (b.x - a.x) * r,
      y: a.y + (b.y - a.y) * r,
      state: a.state,
      anim: a.anim,
      prop: a.prop,
      beat: a.beat,
    };
  }

  function currentBeat(t, frame) {
    if (t >= DURATION) return END_BEAT;
    return D.beats[frame.beat] || D.beats[D.beats.length - 1];
  }

  function sendPope(action, prop) {
    const key = action + "|" + prop;
    if (key === lastPopeKey) return;
    lastPopeKey = key;
    if (pope) {
      // The character SVG is inline now: no iframe and no local-file origin issues.
      pope.setAttribute("data-action", action);
      pope.setAttribute("data-prop", prop);
    }
  }

  /* ---------------- build static panels ---------------- */

  function buildStatCards() {
    const order = ["energy", "mood", "hp", "reputation", "wealth"];
    const byKey = {};
    D.report.lines.forEach(function (row) { byKey[row.key] = row; });
    const grid = $("statGrid");

    order.forEach(function (key) {
      const row = byKey[key];
      if (!row) return;
      const delta = row.after - row.before;
      const card = document.createElement("article");
      card.className = "stat-card";
      card.title = "清晨 " + fmt(row.before) + " → 日终 " + fmt(row.after);

      const top = document.createElement("div");
      top.className = "stat-top";
      const name = document.createElement("span");
      name.className = "stat-name";
      name.textContent = row.label;
      const val = document.createElement("span");
      val.className = "stat-val";
      val.textContent = fmt(row.after);
      const deltaEl = document.createElement("span");
      deltaEl.className = "stat-delta" + (delta < 0 ? " down" : "");
      deltaEl.textContent = signed(delta);
      val.appendChild(deltaEl);
      top.appendChild(name);
      top.appendChild(val);

      const bar = document.createElement("div");
      bar.className = "stat-bar";
      const fill = document.createElement("i");
      fill.style.width = clamp(row.after, 0, 100) + "%";
      bar.appendChild(fill);

      const note = document.createElement("p");
      note.className = "stat-note";
      note.textContent = row.note;

      card.appendChild(top);
      card.appendChild(bar);
      card.appendChild(note);
      grid.appendChild(card);
    });

    const needs = $("needList");
    D.report.needs.forEach(function (row) {
      const chip = document.createElement("div");
      chip.className = "need-chip";
      chip.title = "清晨 " + fmt(row.before) + " → 日终 " + fmt(row.after);
      const label = document.createElement("span");
      label.textContent = row.label;
      const value = document.createElement("strong");
      value.textContent = fmt(row.after);
      const detail = document.createElement("em");
      detail.textContent = fmt(row.before) + " → " + fmt(row.after);
      chip.appendChild(label);
      chip.appendChild(value);
      chip.appendChild(detail);
      needs.appendChild(chip);
    });
  }

  function buildSchedule() {
    const host = $("scheduleList");
    D.schedule.forEach(function (item) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "dayline-item";
      button.dataset.start = String(item.start);
      button.dataset.state = item.state;
      button.setAttribute("aria-current", "false");
      const time = document.createElement("span");
      time.className = "dl-clock";
      time.textContent = item.clock;
      const title = document.createElement("span");
      title.className = "dl-title";
      const pip = document.createElement("span");
      pip.className = "dl-pip";
      pip.setAttribute("aria-hidden", "true");
      title.appendChild(pip);
      title.appendChild(document.createTextNode(item.title));
      button.appendChild(time);
      button.appendChild(title);
      button.addEventListener("click", function () {
        pause();
        setTime(Number(item.start));
      });
      host.appendChild(button);
    });
  }

  function buildJournal() {
    const list = $("journalList");
    D.moments.forEach(function (moment) {
      const li = document.createElement("li");
      li.dataset.m = String(moment.m);
      const time = document.createElement("span");
      time.className = "j-time";
      time.textContent = moment.clock;
      const text = document.createElement("span");
      text.className = "j-text";
      text.textContent = moment.text;
      li.appendChild(time);
      li.appendChild(text);
      li.hidden = true;
      list.appendChild(li);
    });
  }

  function buildReport() {
    const r = D.report;
    $("reportLead").textContent = r.lead;

    function renderRows(host, rows) {
      rows.forEach(function (row) {
        const delta = row.after - row.before;
        const el = document.createElement("div");
        el.className = "report-row";
        const head = document.createElement("div");
        head.className = "rr-head";
        const label = document.createElement("span");
        label.className = "rr-label";
        label.textContent = row.label;
        const values = document.createElement("span");
        values.className = "rr-values";
        values.innerHTML =
          "<b>" + fmt(row.before) + "</b><i>→</i><b>" + fmt(row.after) +
          "</b><em>" + signed(delta) + "</em>";
        head.appendChild(label);
        head.appendChild(values);
        const note = document.createElement("p");
        note.className = "rr-note";
        note.textContent = row.note;
        el.appendChild(head);
        el.appendChild(note);
        host.appendChild(el);
      });
    }

    renderRows($("reportLines"), r.lines);
    renderRows($("reportNeeds"), r.needs);
    const assumptions = $("reportAssumptions");
    r.assumptions.forEach(function (item) {
      const li = document.createElement("li");
      li.textContent = item;
      assumptions.appendChild(li);
    });
    $("reportFootnote").textContent = r.footnote;
  }

  /* ---------------- time and rendering ---------------- */

  function setTime(value) {
    state.t = clamp(value, 0, DURATION);
    scrubber.value = Math.floor(state.t);
    lastMinuteKey = "";
    render(true);
    if (state.t >= DURATION) {
      pause();
      openReport();
    }
  }

  function setPlaying(playing) {
    state.playing = playing;
    updatePlayButton();
  }

  function pause() {
    if (state.playing) {
      state.playing = false;
      updatePlayButton();
    }
  }

  function updatePlayButton() {
    const atEnd = state.t >= DURATION;
    if (state.playing) {
      playSymbol.textContent = "❚❚";
      playLabel.textContent = "暂停";
      playButton.setAttribute("aria-label", "暂停");
    } else if (atEnd) {
      playSymbol.textContent = "↺";
      playLabel.textContent = "再看一遍";
      playButton.setAttribute("aria-label", "再看一遍");
    } else {
      playSymbol.textContent = "▶";
      playLabel.textContent = "继续";
      playButton.setAttribute("aria-label", "继续播放");
    }
  }

  function updateSchedule(t) {
    if (t >= DURATION) t = 0;
    let idx = -1;
    for (let i = 0; i < D.schedule.length; i += 1) {
      if (D.schedule[i].start <= t) idx = i;
    }
    if (idx === lastScheduleIndex) return;
    lastScheduleIndex = idx;
    const buttons = $("scheduleList").children;
    for (let i = 0; i < buttons.length; i += 1) {
      buttons[i].setAttribute("aria-current", i === idx ? "true" : "false");
    }
  }

  function updateJournal(t) {
    const list = $("journalList");
    let visible = 0;
    let lastVisible = null;
    Array.prototype.forEach.call(list.children, function (li) {
      const m = Number(li.dataset.m);
      const show = m <= t + 0.0001;
      li.hidden = !show;
      li.classList.remove("is-now");
      if (show) {
        visible += 1;
        lastVisible = li;
      }
    });
    if (lastVisible) lastVisible.classList.add("is-now");
    if (visible !== lastVisibleJournalCount) {
      lastVisibleJournalCount = visible;
      list.scrollTop = list.scrollHeight;
    }
  }

  function updateScrubber(t) {
    if (document.activeElement !== scrubber) scrubber.value = Math.floor(t);
    scrubber.style.setProperty("--p", (t / DURATION * 100).toFixed(2) + "%");
    scrubber.setAttribute(
      "aria-valuetext",
      "第 " + dayNumber(t) + " 天 " + clockText(t)
    );
  }

  function updateText(frame, beat, t, ended) {
    const phase = phaseAt(t);
    $("periodWord").textContent = phaseWords[phase];
    $("clockText").textContent = clockText(t);
    $("dayWord").textContent = "第 " + dayNumber(t) + " 天";
    $("headerDay").textContent = "冬 · 第 " + dayNumber(t) + " 天";

    $("stateTag").textContent = stateLabels[beat.state] || beat.state;
    $("nowTitle").textContent = beat.title;
    $("nowSummary").textContent = beat.summary;
    $("nowThought").textContent = beat.thought ? "“" + beat.thought + "”" : "";
    $("nowPlace").textContent = beat.place;

    const bubbleText = ended ? "" : (beat.bubble || "");
    if (bubbleText) {
      bubble.textContent = bubbleText;
      bubble.hidden = false;
    } else {
      bubble.hidden = true;
      bubble.textContent = "";
    }

    if (beat.state === "sleep" && !ended) {
      $("nightNoteText").textContent = beat.summary;
      $("nightNote").hidden = false;
    } else {
      $("nightNote").hidden = true;
    }

    const live = "第 " + dayNumber(t) + " 天 " + clockText(t) + "，" +
      beat.title + "。" + beat.summary;
    if (live !== lastLiveText) {
      lastLiveText = live;
      $("liveState").textContent = live;
    }
  }

  function render(force) {
    const t = state.t;
    const frame = getFrame(t);
    const ended = t >= DURATION;
    const beat = currentBeat(t, frame);
    const phase = phaseAt(t);

    town.dataset.phase = phase;
    town.dataset.state = beat.state;
    town.dataset.sleeping = (!ended && beat.state === "sleep") ? "true" : "false";

    carrier.style.left = frame.x + "%";
    carrier.style.top = frame.y + "%";

    const action = ended ? "idle" : frame.anim;
    const prop = ended ? "none" : frame.prop;
    sendPope(action, prop);

    const minuteKey = Math.floor(t) + "|" + (ended ? "end" : "live") + "|" + phase;
    if (force || minuteKey !== lastMinuteKey) {
      lastMinuteKey = minuteKey;
      updateText(frame, beat, t, ended);
      updateJournal(t);
      updateSchedule(t);
      updateScrubber(t);
      updatePlayButton();
    } else {
      updateScrubber(t);
    }

    if (frame.beat !== lastRenderedBeat) lastRenderedBeat = frame.beat;
  }

  /* ---------------- report dialog ---------------- */

  function openReport() {
    if (!reportDialog || reportDialog.open) return;
    if (typeof reportDialog.showModal === "function") reportDialog.showModal();
    else reportDialog.setAttribute("open", "");
  }

  function closeReport() {
    if (!reportDialog) return;
    if (reportDialog.open && typeof reportDialog.close === "function") reportDialog.close();
    else reportDialog.removeAttribute("open");
  }

  function resetDay() {
    closeReport();
    state.t = 0;
    reportOpenedForEnd = false;
    lastVisibleJournalCount = -1;
    scrubber.value = "0";
    state.playing = true;
    updatePlayButton();
    render(true);
  }

  function onReachEnd() {
    updatePlayButton();
    if (!reportOpenedForEnd) {
      reportOpenedForEnd = true;
      window.setTimeout(function () {
        openReport();
      }, 500);
    }
  }

  if (reportDialog) {
    $("reportBtn").addEventListener("click", openReport);
    $("reportClose").addEventListener("click", closeReport);
    $("reportCloseBottom").addEventListener("click", closeReport);
    $("againBtn").addEventListener("click", resetDay);
    reportDialog.addEventListener("click", function (event) {
      if (event.target === reportDialog) closeReport();
    });
  }

  /* ---------------- controls ---------------- */

  playButton.addEventListener("click", function () {
    if (state.t >= DURATION) {
      resetDay();
      return;
    }
    setPlaying(!state.playing);
  });

  Array.prototype.forEach.call(document.querySelectorAll(".speeds button"), function (button) {
    button.addEventListener("click", function () {
      state.speed = Number(button.dataset.speed) || 1;
      Array.prototype.forEach.call(document.querySelectorAll(".speeds button"), function (other) {
        other.setAttribute("aria-pressed", other === button ? "true" : "false");
      });
    });
  });

  scrubber.addEventListener("input", function () {
    state.playing = false;
    updatePlayButton();
    const value = Number(scrubber.value);
    state.t = clamp(value, 0, DURATION);
    lastMinuteKey = "";
    render(true);
    if (state.t >= DURATION) {
      updatePlayButton();
    }
  });

  document.addEventListener("keydown", function (event) {
    const target = event.target;
    const tag = target && target.tagName ? target.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "button" || tag === "a" || tag === "textarea") return;
    if (event.code === "Space") {
      event.preventDefault();
      if (state.t >= DURATION) resetDay();
      else setPlaying(!state.playing);
    }
  });

  /* ---------------- boot ---------------- */

  // A quiet hook for screenshots and for sharing a specific moment:
  //   index.html?t=660&play=0   -> 17:00, paused
  const queryT = Number(params.get("t"));
  if (Number.isFinite(queryT)) {
    state.t = clamp(queryT, 0, DURATION);
  }
  if (params.get("play") === "0") state.playing = false;
  if (state.t >= DURATION) state.playing = false;

  buildStatCards();
  buildSchedule();
  buildJournal();
  buildReport();
  scrubber.max = String(DURATION);
  scrubber.value = String(Math.floor(state.t));
  render(true);

  let lastTimestamp = null;
  function tick(timestamp) {
    if (lastTimestamp === null) lastTimestamp = timestamp;
    const dt = Math.min(0.1, (timestamp - lastTimestamp) / 1000);
    lastTimestamp = timestamp;

    if (state.playing) {
      const frame = getFrame(state.t);
      let rate = 10 * state.speed; // 1× = 每秒 10 个游戏分钟
      if (frame.state === "walk") rate *= 0.4; // 巡唱放慢
      else if (frame.state === "gather") rate *= 0.5; // 小聚也放慢
      else if (frame.state === "sleep") rate *= 4; // 夜里快进
      state.t = Math.min(DURATION, state.t + dt * rate);
      if (state.t >= DURATION) {
        state.playing = false;
        render(true);
        onReachEnd();
      } else {
        render(false);
      }
    }
    window.requestAnimationFrame(tick);
  }
  window.requestAnimationFrame(tick);
})();
