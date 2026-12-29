import { $, status } from "./dom.js";

export function createTimeline({ state, drawer, render, search, editor, card, clone, pages, calendarPage, selectDraft, clear, filterTag }) {
  $("open-guide").onclick = () => editor.focus();
  $("clear-filters").addEventListener("click", () => requestAnimationFrame(clear));
  const dateKey = time => new Date(time).toDateString();
  const month = new Date();
  month.setDate(1);
  $("prev").onclick = () => {month.setMonth(month.getMonth()-1); render();};
  $("next").onclick = () => {month.setMonth(month.getMonth()+1); render();};
  function activity(list) {
    const counts = new Map();
    for (const n of list) {
      const d = dateKey(n.time);
      counts.set(d, (counts.get(d) || 0) + 1);
    }
    const grid = $("activity");
    grid.replaceChildren();
    $("activity-title").textContent = month.toLocaleString("en",{month:"long",year:"numeric"});
    const today = dateKey(new Date());
    const date = new Date(month);
    date.setDate(1-month.getDay());
    do {
      const d = dateKey(date), count = counts.get(d) || 0;
      const cell = clone(".activity-day");
      cell.textContent = date.getDate();
      cell.onclick = () => {
        state.day = state.day === d ? "" : d;
        drawer(false);
        render();
      };
      cell.title = d + " · " + count + (count === 1 ? " memo" : " memos");
      cell.setAttribute("aria-label",cell.title);
      cell.disabled = !count;
      cell.classList.toggle("outside",date.getMonth() !== month.getMonth());
      cell.classList.toggle("today",d === today);
      cell.classList.toggle("selected",state.day === d);
      grid.append(cell);
      date.setDate(date.getDate()+1);
    } while (date.getMonth() === month.getMonth() || date.getDay() !== 0);
  }
  // Compare UTC strings to retain SQLite's sub-millisecond ordering.
  function descending(a,b) { return a === b ? 0 : a > b ? -1 : 1; }
  function showTimeline() {
    const list = state.notes.filter(n => n.archived === state.archived && (!state.detail || n.id===state.detail));
    const counts = new Map();
    for (const n of list) for (const t of n.tags) counts.set(t,(counts.get(t)||0)+1);
    $("tags").replaceChildren();
    $("tags-title").hidden = !counts.size;
    for (const [t,count] of state.tagTree ? [...counts].sort() : counts) {
      const b = clone(".tag-filter");
      b.onclick = () => { drawer(false); filterTag(t); };
      b.classList.toggle("active",state.tag === t);
      b.textContent = state.tagTree ? t.split("/").pop() : t;
      const badge = clone(".tag-count");
      badge.textContent = count;
      b.append(badge);
      if (state.tagTree) {
        b.style.paddingLeft = 8 + 14 * (t.split("/").length - 1) + "px";
        b.title = t;
      }
      $("tags").append(b);
    }
    $("title").textContent = state.detail ? "Memo" : state.archived ? "Archived" : "Home";
    $("views-toggle").textContent = state.archived ? "Archived" : "Timeline";
    $("composer").hidden = state.archived;
    $("archive").classList.toggle("active",state.archived);
    $("home").classList.toggle("active",!state.archived);
    activity(list);
    const query = search.value.trim().toLowerCase();
    const visible = list.filter(n => (!state.viewIds || state.viewIds.has(n.uid)) && (!state.tag || n.tags.includes(state.tag)) &&
      (!state.day || dateKey(n.time) === state.day) && n.content.toLowerCase().includes(query))
      .sort((a,b) => Number(b.id === state.newest) - Number(a.id === state.newest) ||
        Number(b.pinned) - Number(a.pinned) ||
        descending(a.createTime,b.createTime) || descending(a.uid,b.uid));
    const feed = $("feed");
    const calendar = /^\/calendar(?:\/|$)/.test(location.pathname);
    const page = calendar ? ["Calendar", calendarPage] : pages[location.pathname];
    $("calendar-view").hidden = !calendar;
    $("insights").hidden = calendar;
    $("calendar").classList.toggle("active",calendar);
    if (!calendar) {
      selectDraft(null);
      $("cal-memos").replaceChildren();
      if ($("composer").parentNode !== $("timeline")) $("status").before($("composer"));
    }
    $("notebook").dataset.page = page ? page[0].toLowerCase() : "";
    $("page-nav").replaceChildren();
    for (const id of ["map","attachments"]) $(id).classList.toggle("active",location.pathname === "/"+id);
    $("view-editor").hidden = location.pathname !== "/views";
    $("clear-filters").hidden = true;
    $("empty").hidden = true;
    if (page) {
      $("title").textContent = page[0];
      $("composer").hidden = true;
      return page[1](feed,visible)?.catch(e => status(e.message));
    }
    feed.replaceChildren();
    if (state.tag || state.day || query) {
      const filters = $("clear-filters");
      filters.hidden = false;
      filters.textContent = "Clear filters · " + [state.tag && "#"+state.tag,state.day,query].filter(Boolean).join(" · ")+" ×";
    }
    $("export").onclick = () => {
      const a = node("a");
      a.href = URL.createObjectURL(new Blob([visible.map(n=>n.content).join("\n\n---\n\n")],{type:"text/markdown"}));
      a.download = "memos.md";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    if (state.detail && !list.length) return feed.append(clone(".missing-memo"));
    for (const n of visible) feed.append(card(n));
    if (!visible.length) {
      $("empty-home").hidden = !!list.length || state.archived;
      $("empty-archive").hidden = !!list.length || !state.archived;
      $("empty-filter").hidden = !list.length;
      $("empty").hidden = false;
    }
  }
  return showTimeline;
}
