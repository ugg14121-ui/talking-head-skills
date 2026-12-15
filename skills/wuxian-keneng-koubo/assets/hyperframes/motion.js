const settings = JSON.parse(document.getElementById("motion-settings").textContent);
const timeline = gsap.timeline({ paused: true });
window.__timelines = { cut: timeline };

const fullScreen = { x: 0, y: 0, scale: 1, clipPath: "inset(0px 0px 0px 0px round 0px)" };
const circle = {
  x: 712 - settings.crop[0] * settings.scale,
  y: 326 - settings.crop[1] * settings.scale,
  scale: settings.scale,
  clipPath: `inset(${settings.crop[1]}px ${1080-settings.crop[0]-settings.crop[2]}px ${1920-settings.crop[1]-settings.crop[2]}px ${settings.crop[0]}px round ${settings.crop[2]/2}px)`,
};
gsap.set("#speaker", fullScreen);

function enter(target, at, offset = 17, duration = .34) {
  timeline.fromTo(target, { opacity: 0, y: offset, filter: "blur(9px)" },
    { opacity: 1, y: 0, filter: "blur(0px)", duration, ease: "power2.out", immediateRender: false }, at);
}

for (const scene of document.querySelectorAll(".scene")) {
  const { begin: start, stop: end, returns } = scene.dataset;
  const at = Number(start);
  const out = Number(end);
  const ease = "power2.inOut";
  const morph = Math.min(.62, (out - at) / 3);
  timeline.to(scene, { opacity: 1, duration: .25 }, at + .09);
  timeline.to("#speaker", { ...circle, duration: morph, ease }, at);
  timeline.to("#vignette", { opacity: 0, duration: .38 }, at);
  timeline.to("#speaker-ring", { opacity: .92, duration: .12 }, at + morph - .08);

  const parts = Array.from(scene.querySelectorAll(".scene-heading,.node,.wire,.media,.credit"));
  const video = scene.dataset.video ? document.getElementById(scene.dataset.video) : null;
  for (const part of [...parts, ...(video ? [video] : [])]) {
    gsap.set(part, { opacity: 0 });
    const begin = Number(part.dataset.at ?? start);
    const animation = Math.min(.34, out - begin);
    if (part.classList.contains("wire")) {
      timeline.fromTo(part, { opacity: 0, scaleX: .03 },
        { opacity: 1, scaleX: 1, duration: animation, immediateRender: false }, begin);
    } else {
      enter(part, begin, 17, animation);
    }
  }
  if (returns === "yes") {
    const expandAt = out - morph;
    timeline.to("#speaker-ring", { opacity: 0, duration: .14 }, expandAt);
    timeline.to("#speaker", { ...fullScreen, duration: morph, ease }, expandAt);
    timeline.to("#vignette", { opacity: 1, duration: .35 }, out - .35);
    timeline.to(scene, { opacity: 0, filter: "blur(8px)", duration: morph }, expandAt);
    if (video) timeline.to(video, { opacity: 0, duration: morph }, expandAt);
  }
}

for (const headline of document.querySelectorAll(".headline")) {
  const at = Number(headline.dataset.at);
  const end = Number(headline.dataset.stop);
  const letters = headline.querySelectorAll(".headletter");
  gsap.set(letters, { opacity: 0 });
  if (!at) gsap.set(headline, { opacity: 1 });
  else timeline.set(headline, { opacity: 1 }, at);
  timeline.fromTo(letters, { opacity: 0, y: 12, filter: "blur(14px)" },
    { opacity: 1, y: 0, filter: "blur(0px)", duration: .29, stagger: .038, immediateRender: false }, at);
  const cursive = headline.querySelector(".cursive");
  if (cursive) {
    gsap.set(cursive, { opacity: 0 });
    enter(cursive, at + .16, 0);
  }
  if (end < settings.duration) {
    timeline.to(headline, { opacity: 0, filter: "blur(11px)", duration: .24 }, end - .24);
  }
}

for (const caption of document.querySelectorAll(".caption")) {
  const at = Number(caption.dataset.at);
  const end = Number(caption.dataset.stop);
  if (!at) gsap.set(caption, { opacity: 1 });
  else timeline.set(caption, { opacity: 1 }, at);
  timeline.set(caption, { opacity: 0 }, end);
}
