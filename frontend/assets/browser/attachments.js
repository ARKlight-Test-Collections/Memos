import { $ } from "./dom.js";

export function createAttachments({ api, drawer, render, clone }) {
  let kind = "All";
  async function attachmentsPage(feed) {
    feed.replaceChildren();
    const {attachments} = await api("attachments");
    if (location.pathname !== "/attachments") return;
    const shown = attachments.filter(f => kind === "All" || f.kind === kind);
    feed.replaceChildren();
    let month = "", grid;
    for (const f of shown) {
      const m = new Date(f.createTime).toLocaleDateString(undefined,{month:"long",year:"numeric"});
      if (m !== month) {
        month = m;
        const group = clone(".attachment-month");
        group.querySelector(".month-title").textContent = m;
        grid = group.querySelector(".attachment-grid");
        feed.append(group);
      }
      const link = clone(".attachment-row");
      link.href = "/api/files/"+f.id;
      link.download = f.filename;
      if (f.previewable) {
        const img = clone(".attachment-preview");
        img.src = link.href;
        link.append(img);
      } else {
        const icon = clone(".attachment-template .file-icon");
        icon.textContent = f.kind === "Audio" ? "🎵" : "📄";
        link.append(icon);
      }
      const name = clone(".attachment-name");
      name.textContent = f.filename+" · "+Math.ceil(f.size/1024)+" KB";
      link.append(name);
      grid.append(link);
    }
    if (!shown.length) feed.append(clone(".attachment-template .page-empty"));
    const filters = clone(".attachment-filters");
    for (const control of filters.querySelectorAll("button")) {
      control.classList.toggle("active",control.value === kind);
      control.onclick = () => { kind = control.value; drawer(false); render(); };
    }
    $("page-nav").replaceChildren(...filters.childNodes);
  }
  return attachmentsPage;
}
