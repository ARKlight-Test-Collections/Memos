import { $, node, button } from "./dom.js";

export function createAttachments({ api, drawer, render }) {
  let kind = "All";
  const KINDS = {All:()=>true, Media:n=>/\.(png|jpe?g|gif|webp|svg|mp4|webm|mov)$/i.test(n),
    Audio:n=>/\.(mp3|wav|ogg|m4a|flac)$/i.test(n)};
  KINDS.Documents = n => !KINDS.Media(n) && !KINDS.Audio(n);
  async function attachmentsPage(feed) {
    feed.replaceChildren();
    const {attachments} = await api("attachments");
    if (location.pathname !== "/attachments") return;
    const shown = attachments.filter(f => KINDS[kind](f.filename));
    feed.replaceChildren();
    let month = "", grid;
    for (const f of shown) {
      const m = new Date(f.createTime).toLocaleDateString(undefined,{month:"long",year:"numeric"});
      if (m !== month) { month = m; grid = node("div","","attachment-grid"); feed.append(node("h2",m,"month-title"),grid); }
      const link = node("a","","attachment-row");
      link.href = "/api/files/"+f.id;
      link.download = f.filename;
      if (KINDS.Media(f.filename) && !/\.(svg|mp4|webm|mov)$/i.test(f.filename)) {
        const img = node("img"); img.src = link.href; img.alt = ""; link.append(img);
      } else link.append(node("span",KINDS.Audio(f.filename) ? "🎵" : "📄","file-icon"));
      link.append(node("span",f.filename+" · "+Math.ceil(f.size/1024)+" KB"));
      grid.append(link);
    }
    if (!shown.length) feed.append(node("p","No attachments yet","page-empty"));
    $("page-nav").replaceChildren(node("p","Attachments","rail-label"), ...Object.keys(KINDS).map(k =>
      button({All:"☰",Media:"🖼",Audio:"🎵",Documents:"📄"}[k]+" "+k, () => { kind = k; drawer(false); render(); }, k === kind ? "active" : "")));
  }
  return attachmentsPage;
}
