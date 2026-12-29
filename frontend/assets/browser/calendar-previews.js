import {node} from "./dom.js";

const imageFile = file => /\.(png|jpe?g|webp|gif|avif)$/i.test(file.filename);

function* imageSources(blocks) {
  for (const block of blocks) {
    if (typeof block === "string") continue;
    const [tag, attrs, children] = block;
    if (tag === "img" && attrs.src) {
      const url = URL.parse(attrs.src,location.href);
      if (url && (url.protocol === "https:" || url.origin === location.origin)) yield url.href;
    }
    yield* imageSources(children);
  }
}

function summarize(entries) {
  const excerpts = [], photos = new Set();
  for (const note of entries) {
    if (note.calendarExcerpt) excerpts.push(note.calendarExcerpt);
    else {
      const file = note.files.find(f => !imageFile(f));
      if (file) excerpts.push({text:file.filename});
    }
    if (photos.size >= 2) continue;
    const candidates = [...imageSources(note.blocks),
      ...note.files.filter(imageFile).map(f => location.origin+"/api/files/"+f.id)];
    const photo = candidates.find(src => !photos.has(src));
    if (photo) photos.add(photo);
  }
  return {excerpts,photos:[...photos]};
}

// Only the browser knows the available line count after the rail and panel resize.
function paint(cell, summary, width, height) {
  const preview = cell.querySelector(".cal-preview");
  const {excerpts, photos} = summary;
  const compact = width < 64 || height < 66;
  const slim = width < 100;
  const images = compact ? photos.slice(0,1) : height >= 84 ? photos.slice(0,slim ? 1 : 2) : [];
  const rows = compact ? 0 : Math.max(0,Math.floor((height - 48 - (images.length ? 40 : 0))/18));
  const lone = excerpts.length === 1;
  const overflow = rows > 1 && excerpts.length > rows;
  preview.replaceChildren();
  if (compact && !images.length) preview.append(node("span","","cal-mark"));
  const shown = excerpts.slice(0,overflow ? rows-1 : rows);
  for (const {text,isCode} of shown) {
    const line = node("span",lone ? text : text.split("\n",1)[0],"cal-excerpt");
    line.classList.toggle("code",!!isCode);
    line.classList.toggle("lone",lone);
    line.style.setProperty("--lines",Math.min(rows,(slim ? 2 : 3) - Number(!!images.length)));
    preview.append(line);
  }
  if (overflow) preview.append(node("span","+"+(excerpts.length-shown.length)+" more","cal-more"));
  if (!images.length) return;
  const strip = node("span","",compact ? "cal-photos compact" : "cal-photos");
  for (const src of images) {
    const image = node("img");
    image.alt = "";
    image.referrerPolicy = "no-referrer";
    image.onerror = () => {
      if (!preview.contains(image)) return;
      summary.photos = summary.photos.filter(url => url !== src);
      paint(cell,summary,width,height);
    };
    image.src = src;
    strip.append(image);
  }
  preview.append(strip);
}

export function observePreviews() {
  const summaries = new WeakMap();
  const observer = new ResizeObserver(changes => {
    for (const {target} of changes) {
      if (!target.isConnected || !target.offsetWidth) continue;
      paint(target,summaries.get(target),target.offsetWidth,target.offsetHeight);
    }
  });
  return {
    observe(cell,entries) {
      summaries.set(cell,summarize(entries));
      observer.observe(cell);
    },
    disconnect() { observer.disconnect(); },
  };
}
