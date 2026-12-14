import { copyFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs';

const project = (path) => new URL(path, import.meta.url);
const edit = JSON.parse(readFileSync(project('./edit.json'), 'utf8'));
const escape = (text) => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const asset = (path) => {
  if (!/^assets\/[a-zA-Z0-9._/-]+$/.test(path) || path.split('/').includes('..') || !existsSync(project(path))) {
    throw new Error(`Invalid or missing project asset: ${path}`);
  }
  return path;
};
const presenter = asset(edit.presenter);
const voice = asset(edit.voice);
asset('assets/caption.ttf');
copyFileSync(project('./node_modules/gsap/dist/gsap.min.js'), project('./assets/gsap.min.js'));
if (!Number.isFinite(edit.duration) || !Number.isFinite(edit.audioDuration) ||
    edit.duration <= 0 || edit.audioDuration <= 0 || edit.audioDuration > edit.duration) {
  throw new Error('Provide valid video and audio durations from ffprobe');
}
for (const [name, ranges] of Object.entries({
  heading: [...edit.titles, ...edit.chapters],
  question: edit.question ? [edit.question] : [],
  broll: edit.broll,
  cards: edit.cards,
  captions: edit.captions
})) {
  let previousEnd = 0;
  for (const [start, end] of ranges.toSorted((a, b) => a[0] - b[0])) {
    if (!Number.isFinite(start) || !Number.isFinite(end) || start < previousEnd || end <= start || end > edit.duration) {
      throw new Error(`Invalid or overlapping ${name} time range: ${start}‒${end}`);
    }
    previousEnd = end;
  }
}
const clip = (id, type, start, end, track, html) =>
  `  <div id="${id}" class="clip ${type}" data-start="${start}" data-duration="${(end - start).toFixed(4)}" data-track-index="${track}">${html}</div>`;
const pieces = [];
const motions = [];

// Short sounds recovered from repeated events in the reference mix.
const sfx = {
  click: { duration: .16, volume: .16 },
  'double-tap': { duration: .16, volume: .20 },
  emphasis: { duration: .206021, volume: .18 }
};
const soundCandidates = [];
const suggestSound = (time, name, priority) => soundCandidates.push({ time, name, priority });

for (const [index, [start, end, subject, hook]] of edit.titles.entries()) {
  pieces.push(clip(`title-${index}`, 'headline', start, end, 3,
    `<span class="headline__topic">${escape(subject)}</span><span class="headline__hook">${escape(hook)}</span>`));
}

for (const [index, [start, end, title]] of edit.chapters.entries()) {
  const id = `chapter-${index}`;
  pieces.push(clip(id, 'ribbon', start, end, 3,
    `<span class="ribbon__shape"></span><span class="ribbon__text">${escape(title)}</span>`));
  motions.push(`timeline.fromTo('#${id}', {x:-745}, {x:0, duration:.28, ease:'power2.out'}, ${start});`);
  suggestSound(start, 'click', 1);
}

if (edit.question) {
  const [start, end, firstLine, secondLine] = edit.question;
  pieces.push(clip('question', 'question', start, end, 4,
    `<div class="question__tag">提问</div><div class="question__lines"><div>${escape(firstLine)}</div><div>${escape(secondLine)}</div></div>`));
  motions.push(`timeline.fromTo('#question', {scaleX:.12}, {scaleX:1, duration:.25, ease:'power2.out'}, ${start});`);
  suggestSound(start, 'double-tap', 3);
}

for (const [index, [start, end, media, backdrop, credit, sourceStart = 0]] of edit.broll.entries()) {
  const id = `broll-${index}`;
  const file = asset(media);
  const background = asset(backdrop);
  const video = /\.mp4$/i.test(file);
  const foreground = video ? '' : `<img class="broll__still" src="${file}" alt="">`;
  pieces.push(clip(id, 'broll', start, end, 1,
    `<img class="broll__blur" src="${background}" alt="">${foreground}`));
  if (video) {
    if (!Number.isFinite(sourceStart) || sourceStart < 0) throw new Error(`Invalid trim in ${id}`);
    pieces.push(`  <video id="${id}-video" class="clip broll__video" src="${file}" data-start="${start}" data-duration="${(end - start).toFixed(4)}" data-media-start="${sourceStart}" data-track-index="2" muted playsinline></video>`);
  }
  if (credit) {
    pieces.push(clip(`${id}-credit`, 'broll-credit', start, end, 5,
      `<div class="broll__credit">${escape(credit)}</div>`));
  }
}

for (const [index, [start, end, title, labels, values]] of edit.cards.entries()) {
  const id = `comparison-${index}`;
  if (![2, 3].includes(labels.length) || labels.length !== values.length) {
    throw new Error(`Provide 2 or 3 columns and one value per column in ${id}`);
  }
  const columns = labels.map((label) => `<span>${escape(label)}</span>`).join('');
  const entries = values.map(([time, value], col) => {
    if (!(time >= start && time < end)) throw new Error(`Invalid value timing in ${id}`);
    const selector = `#${id}-value-${col}`;
    motions.push(`timeline.fromTo('${selector}', {opacity:0, scale:.92}, {opacity:1, scale:1, duration:.18, ease:'power2.out'}, ${time});`);
    suggestSound(time, 'click', 2);
    return `<span class="comparison__value" id="${selector.slice(1)}">${escape(value)}</span>`;
  }).join('');
  pieces.push(clip(id, 'comparison', start, end, 4,
    `<div class="comparison__tag">${escape(title)}</div><div class="comparison__grid" style="--columns:${labels.length}">${columns}${entries}</div>`));
  suggestSound(start, 'double-tap', 3);
}

const line = (id, content, position = '', mask = false) =>
  `<div class="caption__line ${position ? `caption__line--${position}` : ''}${mask ? ' caption__line--mask' : ''}"><span id="${id}" class="caption__ink"><span class="caption__text">${content}</span></span></div>`;
const blue = (id, text) => `<span id="${id}" class="caption__blue">${escape(text)}</span>`;

for (const [index, [start, end, speech, emphasis, layout, extra]] of edit.captions.entries()) {
  const inside = (ranges) => ranges.some(([from, to]) => (start + end) / 2 >= from && (start + end) / 2 < to);
  const block = inside(edit.cards) ? 'card' : inside(edit.broll) ? 'broll' : '';
  const id = `caption-${index}`;
  const baseId = `${id}-base`;
  const blueId = `${id}-blue`;
  const slide = edit.captionMotion.slideInAt.includes(start);
  const previous = edit.captions[index - 1];
  const continued = previous && start === previous[1] && speech === previous[2];
  if (!continued) {
    motions.push(slide
      ? `slideCaption('#${baseId}', ${start});`
      : `riseCaption('#${baseId}', ${start});`);
    if (slide) suggestSound(start, 'click', 1);
  }
  const reveal = emphasis ? edit.captionMotion.emphasisAt[start] : undefined;
  if (emphasis && !(reveal >= start && reveal < end)) {
    throw new Error(`Invalid emphasis timing for caption at ${start}s`);
  }
  let html;
  if (layout === '大字' || layout === '下行') {
    const position = block === 'card' ? 'card-accent' : layout === '大字' ? 'upper' : 'lower';
    const accentId = `${id}-accent`;
    const basePosition = block !== 'card' && layout === '下行' ? 'stack' : block;
    html = line(baseId, escape(speech), basePosition, !slide && !continued);
    html += line(accentId, blue(blueId, extra), position);
    motions.push(`popCaption('#${accentId}', '#${blueId}', ${reveal}, ${layout === '大字' ? '.72' : '.38'});`);
    suggestSound(reveal, 'emphasis', 3);
  } else {
    const plain = escape(speech);
    if (emphasis && !speech.includes(emphasis)) throw new Error(`Missing emphasis text at ${start}s`);
    html = line(baseId, emphasis ? plain.replace(escape(emphasis), blue(blueId, emphasis)) : plain, block, !slide && !continued);
    if (emphasis) {
      motions.push(`tintCaption('#${blueId}', ${reveal});`);
    }
  }
  pieces.push(clip(id, 'caption', start, end, 6, html));
}

const selectedSounds = [];
if (edit.soundEffects !== false) {
  if (Array.isArray(edit.soundEffects)) {
    for (const [time, name, volume] of edit.soundEffects) {
      if (!Object.hasOwn(sfx, name)) throw new Error(`Unknown sound effect: ${name}`);
      selectedSounds.push({ time, name, volume: volume ?? sfx[name].volume });
    }
    selectedSounds.sort((a, b) => a.time - b.time);
  } else {
    for (const event of soundCandidates.sort((a, b) => a.time - b.time || b.priority - a.priority)) {
      const previous = selectedSounds.at(-1);
      if (previous && event.time - previous.time < .24) {
        if (event.priority > previous.priority) selectedSounds[selectedSounds.length - 1] = event;
      } else {
        selectedSounds.push(event);
      }
    }
  }
}

let previousSoundEnd = 0;
const soundPlan = selectedSounds.flatMap(({ time, name, volume = sfx[name].volume }, index) => {
  if (!Number.isFinite(time) || time < previousSoundEnd - 1e-8 || time >= edit.duration ||
      !Number.isFinite(volume) || volume < 0 || volume > .20) {
    throw new Error(`Invalid or overlapping sound effect at ${time}s`);
  }
  const duration = Math.min(sfx[name].duration, edit.duration - time);
  const file = asset(`assets/sfx/${name}.wav`);
  previousSoundEnd = time + duration;
  pieces.push(`  <audio id="sfx-${index}" class="clip" src="${file}" data-start="${time}" data-duration="${duration.toFixed(6)}" data-track-index="8" data-volume="${volume}"></audio>`);
  return [{ time, name, duration, file, volume }];
});
const voiceVolume = soundPlan.length ? .85 : 1;
writeFileSync(project('./sound-plan.json'), JSON.stringify({ voiceVolume, cues: soundPlan }, null, 2) + '\n');

const html = `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>${escape(edit.title)}</title>
  <link rel="stylesheet" href="style.css">
  <script src="assets/gsap.min.js"></script>
</head>
<body>
<main id="case" data-composition-id="youzhiyuan-talking-head" data-width="1080" data-height="1920" data-duration="${edit.duration}" data-fps="30">
  <div class="backdrop"></div>
  <video id="presenter" class="clip source" src="${presenter}" data-start="0" data-duration="${edit.duration}" data-track-index="0" muted playsinline></video>
  <audio id="voice" src="${voice}" data-start="0" data-duration="${edit.audioDuration}" data-track-index="7" data-volume="${voiceVolume}"></audio>
${pieces.join('\n')}
</main>
<script>
  const timeline = gsap.timeline({paused:true});
  window.__timelines = {'youzhiyuan-talking-head': timeline};
  const palette = getComputedStyle(document.documentElement);
  const white = palette.getPropertyValue('--white').trim();
  const blue = palette.getPropertyValue('--blue').trim();

  function riseCaption(target, time) {
    timeline.fromTo(target, {y:84}, {y:0, duration:7/30, ease:'power1.out'}, time);
  }

  function slideCaption(target, time) {
    timeline.fromTo(target, {x:-900, opacity:.58}, {x:0, opacity:1, duration:10/30, ease:'power1.out'}, time);
  }

  function tintCaption(target, time) {
    timeline.fromTo(target, {color:white}, {color:blue, duration:4/30, ease:'power1.out'}, time);
  }

  function popCaption(target, colorTarget, time, initialScale) {
    timeline.fromTo(target, {scale:initialScale, opacity:0, y:-12}, {
      scale:1.04, opacity:1, y:0, duration:4/30, ease:'power1.out'
    }, time);
    timeline.to(target, {scale:1, duration:5/30, ease:'power2.out'}, time+4/30);
    tintCaption(colorTarget, time+5/30);
  }

  ${motions.join('\n  ')}
</script>
</body>
</html>
`;
writeFileSync(project('./index.html'), html);
