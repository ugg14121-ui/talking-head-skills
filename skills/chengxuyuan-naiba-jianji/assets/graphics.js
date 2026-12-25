(() => {
  "use strict";

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function append(parent, tag, className, text) {
    const node = element(tag, className, text);
    parent.append(node);
    return node;
  }

  function label(parent, item) {
    append(parent, "strong", "ng-title", item.title);
    if (item.text) append(parent, "div", "ng-text", item.text);
  }

  function reveal(timeline, node, time, params = {}) {
    node.style.opacity = "0";
    timeline.fromTo(node, { opacity: 0, y: 22, ...params }, {
      opacity: 1, x: 0, y: 0, scale: 1, duration: .30,
      ease: "power2.out", immediateRender: false
    }, time);
  }

  function startOf(scene, item, index) {
    const time = item.at ?? scene.at + .24 + index * .45;
    if (!Number.isFinite(time) || time < scene.at || time >= scene.end) {
      throw new Error("An item must start within its scene.");
    }
    return time;
  }

  function comparison(parent, _timeline, _scene, item) {
    append(parent, "div", "ng-eyebrow", item.title);
    append(parent, "div", "ng-value", item.value);
    if (item.text) append(parent, "div", "ng-text", item.text);
  }

  function steps(parent, _timeline, _scene, item, index) {
    append(parent, "span", "ng-step-id", String(index + 1).padStart(2, "0"));
    label(append(parent, "div"), item);
    if (item.state === "error") parent.classList.add("ng-error");
    if (item.state === "done") parent.classList.add("ng-done");
  }

  function directional(parent, _timeline, _scene, item) {
    const row = append(parent, "div", "ng-flow-row");
    append(row, "strong", "ng-title", item.title);
    append(row, "span", "ng-arrow", "→");
    append(row, "strong", "ng-title", item.to);
    if (item.text) append(parent, "div", "ng-text", item.text);
  }

  function quote(parent, _timeline, _scene, item) {
    append(parent, "span", "ng-badge", item.title);
    const text = append(parent, "div", "ng-title");
    text.append(document.createTextNode(item.text ?? ""));
    append(text, "em", "", item.emphasis ?? "");
  }

  function gift(parent, timeline, scene, item, index) {
    const box = append(parent, "div", "ng-box");
    append(box, "div", "ng-box-body");
    const lid = append(box, "div", "ng-box-lid");
    const action = append(parent, "div", "ng-gift-action");
    label(action, item);
    const start = startOf(scene, item, index);
    const open = start + Math.min(.45, (scene.end - start) / 4);
    timeline.to(lid, { y: -52, rotation: -22, duration: .36, ease: "power2.out" }, open);
    reveal(timeline, action, open + .12);
  }

  function follow(parent, _timeline, _scene, item) {
    append(parent, "span", "ng-badge", "＋ 关注");
    label(append(parent, "div"), item);
  }

  function bars(parent, timeline, scene, item, index) {
    const header = append(parent, "div", "ng-chart-head");
    append(header, "strong", "ng-title", item.title);
    append(header, "span", "ng-chart-value", item.text ?? String(item.value));
    const track = append(parent, "div", "ng-track");
    const fill = append(track, "div", "ng-fill");
    const values = scene.items.map(entry => entry.value);
    if (values.some(value => !Number.isFinite(value) || value < 0)) {
      throw new Error("Chart values must be finite and nonnegative.");
    }
    fill.style.width = (100 * item.value / Math.max(...values, Number.EPSILON)) + "%";
    timeline.to(fill, { scaleX: 1, duration: .47, ease: "power2.out" },
      startOf(scene, item, index) + .07);
  }

  function trend(parent, timeline, scene) {
    if (!scene.series) return;
    const values = scene.series;
    if (!Array.isArray(values) || values.length < 2 || values.some(value => !Number.isFinite(value))) {
      throw new Error("A trend requires at least two finite numbers.");
    }
    const card = append(parent, "div", "ng-card ng-trend");
    if (scene.trendLabel) append(card, "div", "ng-eyebrow", scene.trendLabel);
    const width = 690;
    const height = 115;
    const low = Math.min(...values);
    const range = Math.max(...values) - low;
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 700 142");
    card.append(svg);
    const points = values.map((value, index) => [
      5 + index * width / (values.length - 1),
      range ? 126 - (value - low) * height / range : 68,
    ]);
    const line = document.createElementNS(svg.namespaceURI, "polyline");
    line.setAttribute("points", points.map(point => point.join(",")).join(" "));
    line.setAttribute("pathLength", "1");
    svg.append(line);
    const start = scene.at + (scene.end - scene.at) * .65;
    reveal(timeline, card, start);
    timeline.to(line, { strokeDashoffset: 0, duration: .55, ease: "power2.out" }, start + .09);
  }

  function textCard(parent, _timeline, _scene, item) {
    label(parent, item);
  }

  function network(parent, timeline, scene, item, index) {
    label(parent, item);
    const angle = (index * 2 * Math.PI / scene.items.length) - Math.PI / 2;
    const dx = Math.cos(angle) * 245;
    const dy = Math.sin(angle) * 166;
    parent.style.setProperty("--node-x", dx + "px");
    parent.style.setProperty("--node-y", dy + "px");
    const edge = element("div", "ng-edge");
    edge.style.width = Math.hypot(dx, dy) + "px";
    edge.style.rotate = Math.atan2(dy, dx) + "rad";
    parent.before(edge);
    timeline.to(edge, { scaleX: 1, duration: .3, ease: "power2.out" },
      startOf(scene, item, index));
  }

  const content = {
    compare: comparison, steps, library: textCard, flow: directional, network,
    chart: bars, audience: textCard, quote, gift, follow,
  };
  const limits = { compare: 2, steps: 4, library: 3, flow: 4, network: 4, chart: 4, audience: 3, quote: 2, gift: 1, follow: 1 };

  function mount(host, timeline, scenes) {
    let previousEnd = 0;
    for (const scene of scenes) {
      const { kind, title, at, end, items } = scene;
      if (!Object.hasOwn(content, kind) || !Array.isArray(items) ||
          items.length === 0 || items.length > limits[kind]) {
        throw new Error("Invalid diagram kind or item count.");
      }
      if (!Number.isFinite(at) || !Number.isFinite(end) || at < previousEnd || end <= at + .45) {
        throw new Error("Diagram times must be ordered, separate and longer than .45s.");
      }
      previousEnd = end;
      const panel = append(host, "section", "ng-panel ng-" + kind);
      panel.style.opacity = "0";
      if (title) append(panel, "h2", "ng-heading", title);
      timeline.to(panel, { opacity: 1, duration: .21 }, at);
      timeline.to(panel, { opacity: 0, duration: .18 }, end - .18);
      if (kind === "library") {
        const grid = append(panel, "div", "ng-grid");
        grid.setAttribute("aria-hidden", "true");
        for (let index = 0; index < 112; index++) append(grid, "i");
        timeline.fromTo(grid.children, { opacity: 0, scale: .5 }, {
          opacity: 1, scale: 1, duration: .16, stagger: .005, immediateRender: false,
        }, at + .06);
      }
      const rows = append(panel, "div", "ng-rows");
      const rendered = [];
      items.forEach((item, index) => {
        const parent = append(rows, "article", "ng-card");
        const time = startOf(scene, item, index);
        content[kind](parent, timeline, scene, item, index);
        if (kind === "audience" && index > 0) {
          timeline.to(rendered, { filter: "brightness(.66)", duration: .22 }, time);
        }
        rendered.push(parent);
        reveal(timeline, parent, time, kind === "quote" ? {x: -18, y: 0} : {});
      });
      if (kind === "network") append(rows, "div", "ng-hub", scene.center);
      if (kind === "chart") trend(panel, timeline, scene);
    }
  }

  window.NaibaGraphics = { mount };
})();
