import { $, node, button } from "./dom.js";
import { observePreviews } from "./calendar-previews.js";

export function createCalendar({ state, navigate, render, api, card, selectDraft, clone }) {
  const previews = observePreviews();
  const narrow = matchMedia("(max-width:767px)");
  let calendarRequest = 0;
  const isoDay = d => [String(d.getFullYear()).padStart(4,"0"),
    String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");
  const calPath = key => "/calendar/"+key.replaceAll("-","/");
  narrow.onchange = () => { if (!$("calendar-view").hidden && state.user) render(); };
  async function calendarPage(feed,visible) {
    const request = ++calendarRequest;
    const today = isoDay(new Date());
    const period = location.pathname.split("/").slice(2).join("/");
    feed.replaceChildren();
    const model = await api("calendar?"+new URLSearchParams({today,period}));
    if (request !== calendarRequest || $("calendar-view").hidden) return;
    if (model.path !== location.pathname) history.replaceState(null,"",model.path+location.search);
    const year = model.mode === "year";
    selectDraft(year ? null : model.date || (narrow.matches ? model.defaultDate : null));
    const groups = new Map();
    for (const note of [...visible].sort((a,b)=>a.time-b.time || a.name.localeCompare(b.name))) {
      const key = isoDay(new Date(note.time));
      if (!groups.has(key)) groups.set(key,[]);
      groups.get(key).push(note);
    }
    const monthPath = calPath(model.month);
    const title = $("cal-title");
    title.textContent = year ? model.title : new Date(model.month+"-01T12:00:00")
      .toLocaleDateString("en-US",{month:"long",year:"numeric"});
    title.onclick = () => navigate(year ? monthPath : monthPath.slice(0,-3));
    for (const key of ["prev","next","today"]) {
      const target = key === "today" && narrow.matches && model.month === today.slice(0,7)
        ? calPath(today) : model[key];
      $("cal-"+key).onclick = () => navigate(target);
    }
    const grid = $("cal-grid");
    const restoreFocus = grid.contains(document.activeElement);
    previews.disconnect();
    grid.replaceChildren();
    grid.classList.toggle("year",year);
    $("cal-panel").hidden = !state.calendarDate;
    // Keep the singleton composer mounted even when no day is selected.
    if ($("composer").parentNode !== $("cal-panel")) $("cal-memos").before($("composer"));
    $("cal-memos").replaceChildren();
    if (year) {
      for (const m of model.months) {
        const choice = button("",()=>navigate(m.path),"cal-month");
        const mini = node("div","","mini-days");
        for (const key of m.weeks.flat()) {
          const day = node("span",String(Number(key.slice(-2))));
          day.classList.toggle("outside",calPath(key.slice(0,7)) !== m.path);
          day.classList.toggle("today",key === today);
          day.classList.toggle("has-memos",groups.has(key));
          mini.append(day);
        }
        choice.append(node("strong",m.title),mini);
        grid.append(choice);
      }
      return;
    }
    grid.append(...clone(".cal-weekdays").children);
    const cells = model.weeks.flat();
    grid.style.setProperty("--weeks",model.weeks.length);
    let peak = 1;
    for (const entries of groups.values()) peak = Math.max(peak,entries.length);
    for (const key of cells) {
      const cell = clone(".cal-cell");
      cell.append(clone(".cal-num"),clone(".cal-preview"));
      cell.onclick = () => navigate(calPath(key));
      cell.dataset.date = key;
      cell.tabIndex = key === (state.calendarDate || model.defaultDate) ? 0 : -1;
      cell.classList.toggle("today",key === today);
      cell.classList.toggle("selected",key === state.calendarDate);
      cell.classList.toggle("outside",!key.startsWith(model.month));
      cell.querySelector(".cal-num").textContent = Number(key.slice(-2));
      if (state.calendarDate === key) cell.setAttribute("aria-current","page");
      const entries = groups.get(key) || [];
      cell.ariaLabel = key+" · "+entries.length+" memos";
      cell.dataset.level = Math.ceil(entries.length * 4 / peak);
      if (entries.length && key.startsWith(model.month)) previews.observe(cell,entries);
      grid.append(cell);
    }
    grid.onkeydown = e => {
      if (!e.target.dataset.date) return;
      const delta = {ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7}[e.key];
      const key = e.key === "Home" ? model.month+"-01" : e.key === "End"
        ? cells.filter(k=>k.startsWith(model.month)).at(-1) : cells[cells.indexOf(e.target.dataset.date)+delta];
      if (!key) return;
      e.preventDefault();
      grid.querySelector('[data-date="'+key+'"]').focus();
    };
    if (restoreFocus) grid.querySelector('[tabindex="0"]')?.focus({preventScroll:true});
    if (!state.calendarDate) return;
    $("cal-date").textContent = new Date(state.calendarDate+"T12:00:00").toLocaleDateString("en-US",
      {weekday:"long",month:"long",day:"numeric"});
    if (!narrow.matches) $("cal-date").append(button("Close",()=>navigate(monthPath)));
    $("composer").hidden = false;
    $("cal-memos").append(...(groups.get(state.calendarDate)||[]).map(card));
  }
  return calendarPage;
}
