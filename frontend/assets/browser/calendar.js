import { $, node, button } from "./dom.js";

export function createCalendar({ state, navigate, render, api, card, selectDraft }) {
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
    for (const note of [...visible].sort((a,b)=>a.time-b.time)) {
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
    for (const name of ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"]) grid.append(node("span",name,"cal-weekday"));
    const cells = model.weeks.flat();
    for (const key of cells) {
      const cell = button("",()=>navigate(calPath(key)),"cal-cell");
      cell.dataset.date = key;
      cell.tabIndex = key === (state.calendarDate || model.defaultDate) ? 0 : -1;
      cell.classList.toggle("today",key === today);
      cell.classList.toggle("selected",key === state.calendarDate);
      cell.classList.toggle("outside",!key.startsWith(model.month));
      cell.append(node("span",String(Number(key.slice(-2))),"cal-num"));
      const entries = groups.get(key) || [];
      cell.ariaLabel = key+" · "+entries.length+" memos";
      if (entries.length) cell.classList.add("has-memos");
      if (!narrow.matches) for (const n of entries.slice(0,2)) {
        cell.append(node("span",n.content.trim().slice(0,120),"cal-excerpt"));
      }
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
