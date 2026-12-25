const { diagrams, chapters, pips, follow, progress, duration } = window.EDIT_TIMING;
const film = gsap.timeline({ paused:true });
window.__timelines = window.__timelines || {};
window.__timelines["film"] = film;

for (const [index, chapter] of chapters.entries()) {
  const { at, end } = chapter;
  const targets = ["#intro-shade", "#chapter-" + index];
  film.fromTo(targets, {opacity:0}, {opacity:1,duration:.27,ease:"power2.out"}, at);
  film.fromTo("#chapter-" + index, {y:24}, {y:0,duration:.32,ease:"power2.out"}, at);
  film.to(targets, {opacity:0,duration:.20,ease:"power1.in"}, end-.20);
}
NaibaGraphics.mount(document.querySelector("#diagrams"), film, diagrams);
NaibaGraphics.mount(document.querySelector("#follow"), film, follow);

const stages = [
  ...diagrams.map(({at,end}) => ({at,end,mode:"diagram"})),
  ...pips.map(({at,end}) => ({at,end,mode:"pip"})),
].sort((a,b) => a.at - b.at);
const runs = [];
for (const stage of stages) {
  const previous = runs.at(-1);
  if (previous && previous.mode === stage.mode && stage.at - previous.end < .50) {
    previous.end = stage.end;
  } else {
    runs.push({...stage});
  }
}
const full = {x:0,y:0,scale:1,borderRadius:0};
const pocket = {x:99,y:970,scale:.285,borderRadius:42};
const presenterInPip = {x:182,y:700,scale:.66,borderRadius:28};
for (const [index, run] of runs.entries()) {
  const {at,end,mode} = run;
  const next = runs[index+1];
  const transition = {duration:.33,ease:"power2.inOut"};
  film.to("#presenter", {...(mode === "pip" ? presenterInPip : pocket),...transition}, at);
  if (!next || next.at - end > .32) {
    film.to("#presenter", {...full,...transition}, Math.min(end, duration));
  }
  film.to("#board", {opacity:1,duration:.24},at);
}
for (const [index, pip] of pips.entries()) {
  film.fromTo(["#pip-"+index,"#pip-label-"+index], {opacity:0},
    {opacity:1,duration:.23,ease:"power1.out"}, pip.at + (index ? 0 : .13));
}

if (progress.length) {
  const nav = document.querySelector("#progress");
  const numberedPips = pips.filter(pip => pip.step);
  for (const [i, label] of progress.entries()) {
    const node = document.createElement("span");
    node.textContent = label;
    nav.append(node);
    for (const pip of numberedPips) {
      const active = i === pip.step - 1;
      film.to(node, {color:active ? "#ffd57d" : "#bfac88",duration:.16},pip.at);
    }
  }
  for (const run of runs.filter(run => run.mode === "pip")) {
    if (!numberedPips.some(pip => pip.at >= run.at && pip.end <= run.end)) continue;
    film.fromTo(nav, {opacity:0}, {opacity:1,duration:.18}, run.at);
    film.to(nav, {opacity:0,duration:.16}, run.end-.16);
  }
}
