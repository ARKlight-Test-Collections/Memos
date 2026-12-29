import { $ } from "./dom.js";
import { createAccount } from "./account.js";
import { createMutations } from "./mutations.js";
import { createEditor } from "./editor.js";
import { createCards } from "./cards.js";
import { createCalendar } from "./calendar.js";
import { createViews } from "./views.js";
import { createMap } from "./map.js";
import { createAttachments } from "./attachments.js";
import { bindNavigation } from "./navigation.js";
import { createTimeline } from "./timeline.js";

const state = {
  notes: [], user: null, editing: null, newest: null, busy: false,
  tag: "", day: "", archived: false, detail: "", viewIds: null,
  calendarDate: null, navigation: 0, tagTree: false,
};
const editor = $("editor"), search = $("search");
const templates = $("memo-templates");
templates.remove();
const clone = selector => templates.querySelector(selector).cloneNode(true);

const drawer = bindNavigation({state, editor, search, navigate, render, resetFilters});
// Late callbacks connect session and mutation responses to the editor after initialization.
const {api, normalize, resume} = createAccount({
  state, route, loadViews: () => loadViews(), selectDraft: (...args) => selectDraft(...args),
});
const {mutate, update} = createMutations({
  state, api, normalize, editor, navigate, render, writeDraft: note => writeDraft(note),
});
const {inline, edit, detachEdit, selectDraft, writeDraft} = createEditor({
  state, templates, editor, render, navigate, clear, mutate,
});
const {locate, mapPage} = createMap({api, navigate, render, clone});
const card = createCards({state, clone, inline, edit, mutate, update, filterTag, locate});
const calendarPage = createCalendar({state, navigate, render, api, card, selectDraft, clone});
const {loadViews, viewsPage} = createViews({state, api, navigate, render, clear, clone});
const attachmentsPage = createAttachments({api, drawer, render, clone});
const pages = {"/views":["Views",viewsPage],"/attachments":["Attachments",attachmentsPage],"/map":["Map",mapPage]};
function render() { return showTimeline(); }
const showTimeline = createTimeline({
  state, drawer, render, search, editor, card, clone,
  pages, selectDraft, clear, filterTag, calendarPage,
});

function filterTag(value) {
  state.tag = state.tag === value ? "" : value;
  render();
}
function resetFilters() {
  state.tag = state.day = "";
  if (search.value) {
    search.value = "";
    search.dispatchEvent(new Event("input",{bubbles:true}));
  }
}
function clear() { state.viewIds = null; resetFilters(); render(); }
function route() {
  state.navigation++;
  drawer(false);
  if (location.pathname !== "/") state.newest = null;
  if (state.editing && !state.busy) {
    detachEdit();
  }
  state.detail = location.pathname.startsWith("/memos/") ? location.pathname.slice(7) : "";
  state.archived = location.pathname === "/archived" || !!state.notes.find(n=>n.id===state.detail)?.archived;
  if (!$("calendar-view").hidden && /^\/calendar(?:\/|$)/.test(location.pathname)) render();
  else clear();
}
function navigate(path, {replace = false, data = null} = {}) {
  history[replace ? "replaceState" : "pushState"](data,"",path);
  route();
}
window.addEventListener("popstate", () => {
  if (!/^\/calendar\/\d{4}$/.test(location.pathname)) $("cal-picker").close();
});
window.onpopstate = route;
resume();
