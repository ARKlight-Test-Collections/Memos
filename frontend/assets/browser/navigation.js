import { $ } from "./dom.js";

export function bindNavigation({ state, editor, search, navigate, render, resetFilters }) {
  const rail = $("sidebar");
  function drawer(open) {
    rail.classList.toggle("open", open);
    $("drawer").setAttribute("aria-expanded", open);
    if (open) $("home").focus();
  }
  $("drawer").onclick = () => drawer(true);
  $("shade").onclick = () => drawer(false);
  $("title").onclick = () => navigate("/");
  $("compose").onclick = () => {navigate("/"); editor.focus();};
  $("all-notes").onclick = () => navigate("/");
  $("calendar").onclick = () => navigate("/calendar");
  $("find").onclick = () => {
    drawer(false);
    $("search-box").classList.add("open");
    search.focus();
  };
  // Collapse after the click lands: collapsing on blur moves the feed under the pointer.
  document.addEventListener("click", e => {
    if (!search.value && !e.target.closest("#search-box,#find")) $("search-box").classList.remove("open");
  });
  for (const [id,menu] of [["views-toggle","view-menu"],["storage","account-menu"]]) {
    $(id).onclick = () => $(menu).classList.toggle("open");
    document.addEventListener("click", e => {
      if (!$(id).contains(e.target)) $(menu).classList.remove("open");
    });
  }
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    document.querySelectorAll(".flyout.open,.format-tools.open").forEach(el => el.classList.remove("open"));
    if (rail.classList.contains("open")) {drawer(false); $("drawer").focus();}
    if (e.target === search) { resetFilters(); search.blur(); render(); }
  });
  $("home").onclick = () => navigate("/");
  $("archive").onclick = () => navigate("/archived");
  search.oninput = render;
  $("search-box").addEventListener("click", event => {
    if (event.target.closest("#clear-search")) requestAnimationFrame(() => {
      render();
      search.focus();
    });
  });
  try { state.tagTree = localStorage.getItem("tag-view-as-tree") === "true"; } catch {}
  $("tag-options").onclick = () => {
    state.tagTree = !state.tagTree;
    try { localStorage.setItem("tag-view-as-tree", String(state.tagTree)); } catch {}
    $("tag-options").setAttribute("aria-pressed", String(state.tagTree));
    render();
  };
  $("create-view").onclick = () => navigate("/views");
  $("attachments").onclick = () => navigate("/attachments");
  $("map").onclick = () => navigate("/map");
  return drawer;
}
