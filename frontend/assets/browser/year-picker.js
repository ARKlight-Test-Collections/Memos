import { $ } from "./dom.js";

function bindLink(link, path, activate) {
  link.href = path + location.search;
  link.onclick = event => {
    if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    activate(link.pathname + link.search);
  };
}

export function createYearPicker({navigate, clone}) {
  const popup = $("cal-picker"), title = $("cal-title"), grid = $("year-months");
  let keyboard = false;
  function place() {
    if (!popup.open) return;
    const rect = title.getBoundingClientRect();
    const top = rect.bottom + 4;
    popup.style.top = top+"px";
    popup.style.left = Math.max(12,Math.min(rect.left,innerWidth-popup.offsetWidth-12))+"px";
    popup.style.maxHeight = Math.max(0,innerHeight-top-12)+"px";
  }
  window.addEventListener("resize",place);
  grid.onkeydown = e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const columns = getComputedStyle(grid).gridTemplateColumns.split(" ").length;
    const step = grid.matches(":dir(rtl)") ? -1 : 1;
    const index = Array.from(grid.children).indexOf(e.target);
    const next = {ArrowRight:index+step,ArrowLeft:index-step,ArrowUp:index-columns,
      ArrowDown:index+columns,Home:0,End:11}[e.key];
    if (next === undefined) return;
    e.preventDefault();
    grid.children[next]?.focus();
  };
  return (year, model, groups, today) => {
    const {month, date} = model;
    const origin = {calendarMonth:month, calendarDate:date};
    title.ariaLabel = title.textContent+", Select month";
    title.ariaExpanded = String(!!year);
    title.onclick = event => {
      keyboard = event.detail === 0;
      navigate("/calendar/"+month.slice(0,4)+location.search,{data:{...origin,calendarOrigin:true}});
    };
    if (!year) {
      popup.close();
      return;
    }
    const dismiss = () => {
      if (history.state?.calendarOrigin) history.back();
      else navigate("/calendar/"+(date || month).replaceAll("-","/")+location.search,{replace:true});
    };
    popup.oncancel = event => { event.preventDefault(); dismiss(); };
    popup.onclick = event => {
      if (event.target !== popup) return;
      const r = popup.getBoundingClientRect();
      if (event.clientX < r.left || event.clientX > r.right ||
          event.clientY < r.top || event.clientY > r.bottom) dismiss();
    };
    $("year-title").textContent = year.title;
    grid.ariaLabel = year.title;
    for (const key of ["prev","next"]) {
      const arrow = $("year-"+key);
      arrow.hidden = year[key] === year.path;
      bindLink(arrow, year[key], path => navigate(path,{replace:true,data:{...history.state,...origin}}));
    }
    const focus = grid.contains(document.activeElement);
    const previous = popup.open ? grid.querySelector('[tabindex="0"]')?.dataset.month : null;
    const tabStop = previous?.startsWith(year.title) ? previous :
      month.startsWith(year.title) ? month : year.title+"-01";
    grid.replaceChildren();
    for (const item of year.months) {
      const key = item.path.slice(10).replace("/","-");
      const link = clone(".cal-month"), name = clone(".month-name"), mini = clone(".mini-days");
      link.dataset.month = key;
      name.textContent = item.title;
      link.tabIndex = key === tabStop ? 0 : -1;
      link.onfocus = () => {
        grid.querySelector('[tabindex="0"]').tabIndex = -1;
        link.tabIndex = 0;
      };
      const current = key === month;
      if (current) link.setAttribute("aria-current","true");
      bindLink(link,item.path+(current && date ? "/"+date.slice(-2) : ""),
        current ? dismiss : path => navigate(path,{replace:true}));
      let count = 0;
      for (const day of item.weeks.flat()) {
        const mark = clone(".mini-day");
        if (!day.startsWith(key)) mark.classList.add("outside");
        else {
          const total = groups.get(day)?.length || 0;
          count += total;
          if (total) mark.dataset.level = "1";
          if (day === today) mark.classList.add("today");
        }
        mini.append(mark);
      }
      link.ariaLabel = item.title+" "+year.title+(count ? " · "+count+(count === 1 ? " memo" : " memos") : "");
      link.append(name,mini);
      grid.append(link);
    }
    const opening = !popup.open;
    if (opening) popup.showModal();
    place();
    if (focus || (opening && keyboard)) grid.querySelector('[tabindex="0"]').focus();
    else if (opening) popup.focus();
    keyboard = false;
  };
}
