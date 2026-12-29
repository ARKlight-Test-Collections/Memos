import { $, node, button, status } from "./dom.js";

export function createViews({ state, api, navigate, render, clear }) {
  $("view-examples").addEventListener("click", event => {
    const example = event.target.closest("button");
    if (example) $("view-title").value ||= example.value;
  });
  const viewsPath = () => "users/" + encodeURIComponent(state.user.username) + "/views";
  async function loadViews() {
    const {memoViews} = await api(viewsPath());
    $("views").replaceChildren(...memoViews.map(view => {
      const row = node("div","","view-row");
      const remove = button("×", () => confirm("Delete view “"+view.title+"”?") &&
        api("users/"+view.name.slice(6),"DELETE").then(() => { clear(); return loadViews(); }).catch(e => status(e.message)));
      remove.ariaLabel = "Delete view " + view.title;
      row.append(button(view.title, () => openView(view).catch(e => status(e.message))), remove);
      return row;
    }));
  }
  async function openView(view) {
    const ids = new Set();
    let token = "";
    do {
      const page = await api("memos?limit=100&filter="+encodeURIComponent(view.filter)+
        (token ? "&cursor="+encodeURIComponent(token) : ""));
      page.items.forEach(m => ids.add(m.uid));
      token = page.nextCursor;
    } while (token);
    navigate("/");
    state.viewIds = ids;
    render();
    $("title").textContent = view.title;
  }
  let editingView = null;
  const viewURL = v => "users/"+v.name.slice(6);
  async function viewsPage(feed) {
    // Bind the visible form synchronously; delayed list results must not reset typed fields.
    feed.replaceChildren();
    const v = editingView, note = $("view-error");
    const title = $("view-title"), icon = $("view-icon"), filter = $("view-filter");
    $("view-heading").textContent = v ? "Edit view" : "Create view";
    note.textContent = "";
    title.value = v?.title || "";
    icon.value = v?.icon?.emoji || "";
    filter.value = v?.filter || "";
    filter.dispatchEvent(new Event("input",{bubbles:true}));
    const send = async validate => {
      const body = {title:title.value.trim(), filter:filter.value.trim()};
      if (!body.title || !body.filter) return note.textContent = "Title and filter are required";
      if (icon.value.trim()) body.icon = {emoji:icon.value.trim()};
      try {
        if (validate) { await api(viewsPath()+"?validateOnly=true","POST",body); return note.textContent = "Filter is valid"; }
        await api(v ? viewURL(v)+"?updateMask=title,filter,icon" : viewsPath(), v ? "PATCH" : "POST", body);
        editingView = null; await loadViews(); navigate("/");
      } catch (e) { note.textContent = e.message; }
    };
    $("cancel-view").onclick = () => { editingView = null; navigate("/"); };
    $("validate-view").onclick = () => send(true);
    $("save-view").onclick = () => send(false);
    const {memoViews} = await api(viewsPath());
    if (location.pathname !== "/views" || v !== editingView) return;
    const manage = node("div","","view-form");
    manage.append(node("h2","Manage"), ...memoViews.map(view => {
      const row = node("div","","view-row");
      row.append(button((view.icon?.emoji||"")+" "+view.title, () => { editingView = view; render(); }),
        button("Delete", () => confirm("Delete view “"+view.title+"”?") &&
          api(viewURL(view),"DELETE").then(async () => { editingView = null; await loadViews(); render(); }).catch(e => status(e.message))));
      return row;
    }));
    if (memoViews.length) feed.append(manage);
  }
  return { loadViews, viewsPage };
}
