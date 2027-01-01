import { BANDS, REACH, bestMoves, byCircuit, inBand, isNear, summarise } from "./stats.js";

const MIN_PER_CIRCUIT = 5;
const TRACKS = 6;
const MOVES = 12;
const LOW = -8; // The chart's vertical range, in seconds gained.
const HIGH = 14;

const $ = (id) => document.getElementById(id);
const percent = (x) => `${Math.round(x * 100)}%`;
const signed = (x) => `${x < 0 ? "−" : "+"}${Math.abs(x).toFixed(1)}`;
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

const data = await fetch("data.json").then((r) => r.json());
const seasons = [...new Set(data.races.map((r) => r.season))];
const state = { seasons: new Set(seasons), circuit: "", gap: 0.8 };
let shown = []; // Attempts that pass the filters, in the order the chart's dots refer to.

const ordinal = (n) => n + (["th", "st", "nd", "rd"][n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] ?? "th");

// Five columns, one message: the best one is coloured and the rest stay quiet.
function columns(groups) {
  const best = Math.max(...groups.map((g) => g.rate));
  return groups
    .map(
      (g) => `<div class="column ${g.n && g.rate === best ? "best" : ""}" title="${g.wins} of ${plural(g.n, "attempt")}">
        <div><strong>${g.n ? percent(g.rate) : "–"}</strong><b style="height:${g.rate * 82}%"></b></div><span>${g.label}</span></div>`,
    )
    .join("");
}

// The slider's answer: how often it worked from about this far back.
function drawHeadline() {
  const s = summarise(shown.filter((a) => isNear(a.gap, state.gap)));
  const gap = `${state.gap.toFixed(1)}\u00a0s`;
  $("headline").innerHTML = s.n
    ? `From ${gap}\u00a0back, <br>it works <span>${percent(s.rate)}</span> <br>of the time.`
    : `From ${gap}\u00a0back, <br><span>nobody</span> <br>tried it.`;
  $("basis").textContent = s.n
    ? `${s.wins} out of ${s.n}, from ${(state.gap - REACH).toFixed(1)} to ${(state.gap + REACH).toFixed(1)} s`
    : "";
  $("gap").setAttribute("aria-valuetext", `${gap} behind: ${s.n ? percent(s.rate) : "no data"}`);
}

function drawScope() {
  const races = data.races.filter(
    (r) => r.complete && state.seasons.has(r.season) && (!state.circuit || r.circuit === state.circuit),
  );
  const s = summarise(shown);
  $("scope").textContent =
    `${plural(s.n, "attempt")} in ${plural(races.length, "race")}` + (s.n ? `, ${percent(s.rate)} worked` : "");
}

function drawBands() {
  const groups = BANDS.map((band) => ({
    label: `${band[0]}–${band[1]}`,
    ...summarise(shown.filter((a) => inBand(a.gap, band))),
  }));
  $("bands").innerHTML = columns(groups);
  $("ranges").textContent =
    "These are small numbers, so the percentages are rough. The 95% ranges are " +
    groups.filter((g) => g.n).map((g) => `${percent(g.low)} to ${percent(g.high)} at ${g.label} s`).join(", ") +
    ".";
}

function drawChart() {
  const width = Math.max(280, $("chart").clientWidth);
  const height = Math.min(600, Math.max(340, width * 0.48));
  const left = 8;
  const plot = height - 46;
  const x = (gap) => left + ((width - left - 8) * gap) / 5;
  const y = (s) => plot * (1 - (Math.max(LOW, Math.min(HIGH, s)) - LOW) / (HIGH - LOW));
  const from = x(Math.max(0, state.gap - REACH));
  const parts = [`<rect x="${from}" y="0" width="${x(state.gap + REACH) - from}" height="${plot}" class="band"/>`];
  for (let t = 0; t <= 5; t++) {
    parts.push(`<text x="${x(t)}" y="${plot + 24}" text-anchor="middle">${t}</text>`);
  }
  parts.push(`<line x1="${left}" x2="${width}" y1="${plot}" y2="${plot}" class="axis"/>
    <text x="${width}" y="${height - 1}" text-anchor="end">Seconds behind before the stop</text>
    <line x1="${x(0)}" y1="${y(0)}" x2="${x(5)}" y2="${y(5)}" class="cross"/>`);
  const radius = width < 480 ? 4 : 5.5;
  // Selected dots last, so they sit on top of the faded ones.
  const order = shown.map((a, i) => [a, i]).sort(([a], [b]) => isNear(a.gap, state.gap) - isNear(b.gap, state.gap) || a.worked - b.worked);
  for (const [a, i] of order) {
    parts.push(`<circle data-i="${i}" cx="${x(a.gap)}" cy="${y(a.gained)}" r="${radius}" class="${a.worked ? "won" : "lost"}${isNear(a.gap, state.gap) ? "" : " faded"}"/>`);
  }
  parts.push(`<text x="${width}" y="18" text-anchor="end" class="name up">Got past</text>
    <text x="${width}" y="${plot - 14}" text-anchor="end" class="name">Didn't</text>`);
  $("chart").innerHTML = `<svg height="${height}" viewBox="0 0 ${width} ${height}" role="img"
    aria-label="Each attempt by gap before the stop and seconds gained. Attempts above the diagonal line got past. The table further down lists them all.">${parts.join("")}</svg>`;
}

function drawReplies() {
  $("replies").innerHTML = columns(
    [1, 2, 3, 4, 5].map((laps) => ({ label: `${laps}`, ...summarise(shown.filter((a) => a.reply === laps)) })),
  );
}

function drawCircuits() {
  const list = byCircuit(shown, MIN_PER_CIRCUIT).filter((c) => c.gained > 0).slice(0, TRACKS);
  $("slide-tracks").hidden = Boolean(state.circuit) || list.length < 2;
  $("circuits").innerHTML = list
    .map(
      (c, i) => `<div class="track ${i === 0 ? "best" : ""}" title="${c.n} attempts"><span>${c.circuit}</span>
        <b style="width:${(c.gained / list[0].gained) * 100}%"></b><strong>${signed(c.gained)}</strong></div>`,
    )
    .join("");
}

function drawMoves() {
  const moves = bestMoves(shown, MOVES);
  $("moves-section").hidden = moves.length === 0;
  $("moves").innerHTML = moves
    .map(
      (m) => `<article class="move"><div class="who">${m.attacker}<span>${m.defender}</span></div>
        <div class="where">${m.circuit} ${m.season}<small>Lap ${m.lap}, from ${ordinal(m.position)}</small></div>
        <dl><div><dt>Before</dt><dd>${m.gap.toFixed(1)} s back</dd></div>
        <div><dt>After</dt><dd class="ahead">${(m.gained - m.gap).toFixed(1)} s ahead</dd></div></dl></article>`,
    )
    .join("");
  $("moves").scrollLeft = 0;
}

function drawTable() {
  $("table").innerHTML = shown
    .map(
      (a) => `<tr><td>${a.circuit} ${a.season}</td><td class="r">${a.lap}</td><td>${a.attacker}</td><td>${a.defender}</td>
        <td class="r">${a.gap.toFixed(1)} s</td><td class="r">${signed(a.gained)} s</td>
        <td class="${a.worked ? "won" : ""}">${a.worked ? "Got past" : "Didn't"}</td></tr>`,
    )
    .join("");
}

// Arrows, a counter and the arrow keys for a rail that already scrolls and snaps by itself.
function carousel(section) {
  const rail = section.querySelector(".rail");
  const [back, next] = section.querySelectorAll("button");
  const slides = () => [...rail.children].filter((s) => !s.hidden);
  const place = (slide) => slide.offsetLeft - slides()[0].offsetLeft;
  const atEnd = () => rail.scrollLeft >= rail.scrollWidth - rail.clientWidth - 2;
  const current = () => {
    const list = slides();
    if (atEnd() && rail.scrollLeft > 0) return list.length - 1;
    return list.findLastIndex((s) => place(s) <= rail.scrollLeft + s.offsetWidth / 2);
  };
  const update = () => {
    if (!slides().length) return;
    section.querySelector("output").textContent = `${current() + 1} of ${slides().length}`;
    back.disabled = rail.scrollLeft <= 2;
    next.disabled = atEnd();
  };
  const step = (by) => {
    const list = slides();
    const first = list.findLastIndex((s) => place(s) <= rail.scrollLeft + 2);
    const target = list[Math.max(0, Math.min(list.length - 1, first + by))];
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    rail.scrollTo({ left: place(target), behavior: calm ? "auto" : "smooth" });
  };
  for (const button of [back, next]) button.addEventListener("click", () => step(Number(button.dataset.step)));
  rail.addEventListener("keydown", (e) => {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!by) return;
    e.preventDefault();
    step(by);
  });
  rail.addEventListener("scroll", update, { passive: true });
  addEventListener("resize", update);
  return update;
}
const updates = [...document.querySelectorAll(".carousel")].map(carousel);

function drawAll() {
  shown = data.attempts.filter((a) => state.seasons.has(a.season) && (!state.circuit || a.circuit === state.circuit));
  drawHeadline();
  drawScope();
  drawBands();
  drawChart();
  drawTable();
  drawReplies();
  drawCircuits();
  drawMoves();
  for (const update of updates) update();
  for (const b of $("seasons").children) b.setAttribute("aria-pressed", state.seasons.has(Number(b.value)));
}

$("seasons").innerHTML = seasons.map((s) => `<button type="button" value="${s}">${s}</button>`).join("");
$("circuit").innerHTML =
  '<option value="">All circuits</option>' +
  [...new Set(data.races.map((r) => r.circuit))].sort().map((c) => `<option>${c}</option>`).join("");
$("left-out").textContent = `I didn't count attempts spoiled by something else: ${data.left_out.map((l) => `${l.reason} (${l.attempts})`).join(", ")}.`;
const incomplete = data.races.filter((r) => !r.complete);
$("incomplete").textContent = incomplete.length
  ? `A few races aren't in here because OpenF1 is missing laps or pit stops for them: ${incomplete.map((r) => `${r.circuit} ${r.season}`).join(", ")}.`
  : "";

$("seasons").addEventListener("click", (e) => {
  const season = Number(e.target.value);
  if (!season) return;
  // From "everything", a click picks that season. After that, clicks add and remove.
  if (state.seasons.size === seasons.length) state.seasons = new Set([season]);
  else if (!state.seasons.delete(season)) state.seasons.add(season);
  if (state.seasons.size === 0) state.seasons = new Set(seasons);
  drawAll();
});
$("circuit").addEventListener("change", (e) => {
  state.circuit = e.target.value;
  drawAll();
});
$("gap").addEventListener("input", (e) => {
  state.gap = Number(e.target.value);
  drawHeadline();
  drawChart();
});
document.addEventListener("pointermove", (e) => {
  const a = shown[e.target.dataset?.i];
  const tip = $("tip");
  tip.style.opacity = a ? 1 : 0;
  if (!a) return;
  tip.textContent = `${a.attacker} on ${a.defender}, ${a.circuit} ${a.season}, lap ${a.lap}. ${a.gap.toFixed(1)} s behind, ${a.gained < 0 ? "lost" : "gained"} ${Math.abs(a.gained).toFixed(1)} s.`;
  const left = Math.min(e.clientX + 14, innerWidth - 264);
  tip.style.transform = `translate(${Math.max(8, left)}px, ${Math.min(e.clientY + 16, innerHeight - 90)}px)`;
});
function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  $("theme").setAttribute("aria-checked", theme === "dark");
}
$("theme").addEventListener("click", () => {
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setTheme(theme);
  try {
    localStorage.setItem("theme", theme);
  } catch {
    // Storage can be blocked. The switch still works, it just is not remembered.
  }
});
setTheme(document.documentElement.dataset.theme ?? "light");

let width = innerWidth;
addEventListener("resize", () => {
  if (innerWidth !== width) drawChart(); // Phones fire resize when the address bar hides.
  width = innerWidth;
});

drawAll();

// Bars grow the first time a slide comes into view.
const grow = new IntersectionObserver(
  (entries) => {
    for (const { target, isIntersecting } of entries) {
      if (!isIntersecting) continue;
      target.classList.remove("waiting");
      grow.unobserve(target);
    }
  },
  { threshold: 0.3 },
);
for (const slide of document.querySelectorAll(".slide")) {
  slide.classList.add("waiting");
  grow.observe(slide);
}
