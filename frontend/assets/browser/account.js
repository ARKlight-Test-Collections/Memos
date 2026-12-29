import { $, status } from "./dom.js";

export function createAccount({ state, route, loadViews, selectDraft }) {
  const form = $("auth"), username = $("username"), password = $("password");
  const login = $("login"), signup = $("signup"), message = $("auth-message");
  $("notebook").hidden = true;
  form.hidden = true;
  document.body.classList.add("session-ready");

  const systemDark = matchMedia("(prefers-color-scheme: dark)");
  function theme(mode) {
    document.documentElement.dataset.theme = mode === "system" ? (systemDark.matches ? "dark" : "light") : mode;
    document.querySelectorAll(".themes button").forEach(b => b.setAttribute("aria-pressed", b.id === mode));
    localStorage.setItem("notebook-theme", mode);
  }
  theme(localStorage.getItem("notebook-theme") || "system");
  systemDark.onchange = () => { if ($("system").ariaPressed === "true") theme("system"); };
  document.querySelectorAll(".themes button").forEach(b => b.onclick = () => theme(b.id));
  $("reveal").onclick = () => {
    password.type = password.type === "password" ? "text" : "password";
    $("reveal").ariaLabel = password.type === "password" ? "Show password" : "Hide password";
  };
  async function api(path, method="GET", body, note) {
    const headers = state.user && path !== "session" && path !== "signup" ? {"X-Account":String(state.user.id)} : {};
    if (note) headers["If-Match"] = '"' + note.revision + '"';
    if (body && !(body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }
    const res = await fetch("/api/"+path,{method,headers,body});
    if (res.status === 204) return;
    const data = await res.json();
    if (!res.ok) {
      if (res.status === 401 && (method !== "POST" || path.startsWith("memos"))) {
        form.hidden = false;
        $("notebook").hidden = true;
        message.textContent = "Sign in to continue";
      }
      throw Error(typeof data.detail === "string" ? data.detail : "Use a username of 3–40 letters, digits, dots, underscores or hyphens and a password of 8–256 characters.");
    }
    return data;
  }
  function normalize(n) {
    return {...n,id:n.uid,time:Date.parse(n.createTime),archived:n.state==="ARCHIVED"};
  }
  async function start(account) {
    queueMicrotask(() => loadViews().catch(e => status(e.message)));
    if (state.user && state.user.id !== account.id) return location.reload();
    state.user = account;
    form.hidden = true;
    $("composer").hidden = true;
    $("empty").hidden = $("clear-filters").hidden = true;
    $("notebook").hidden = false;
    $("storage").textContent = state.user.username;
    status("Loading…");
    const rows = [];
    for (const state of ["NORMAL","ARCHIVED"]) {
      let cursor = "";
      do {
        const page = await api("memos?limit=200&state="+state+(cursor?"&cursor="+cursor:""));
        rows.push(...page.items.map(normalize));
        cursor = page.nextCursor;
      } while (cursor);
    }
    state.notes = rows;
    selectDraft(null, true);
    status("");
    route();
  }
  form.onsubmit = async e => {
    e.preventDefault();
    login.disabled = signup.disabled = true;
    try {
      const account = await api(e.submitter === signup ? "signup":"session","POST",
        {username:username.value,password:password.value});
      password.value = "";
      await start(account);
    } catch(err) { message.textContent = err.message; status(err.message); }
    finally { login.disabled = signup.disabled = false; }
  };
  $("logout").onclick = async () => {
    try { await api("session","DELETE"); location.replace("/"); }
    catch(err) { status(err.message); }
  };
  function resume() {
    api("session").then(start).catch(err=>{
      if (!state.user) form.hidden = false;
      message.textContent = err.message === "Sign in to continue" || !state.user ? "" : err.message;
      status(err.message);
    });
  }
  return { api, normalize, resume };
}
