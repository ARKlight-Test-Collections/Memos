document.addEventListener("DOMContentLoaded", () => {
  const $ = id => document.getElementById(id);
  const editor = $("editor"), search = $("search");
  let notes = [], editing, tag = "", day = "", archived = false;
  let detail = "", busy = false, user;
  let newest = null;
  const form = $("auth"), username = $("username"), password = $("password");
  const login = $("login"), signup = $("signup"), message = $("auth-message");
  const templates = $("memo-templates");
  templates.remove();
  const clone = selector => templates.querySelector(selector).cloneNode(true);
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

  async function api(path, method="GET", body, note) {
    const headers = user && path !== "session" && path !== "signup" ? {"X-Account":String(user.id)} : {};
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
    if (user && user.id !== account.id) return location.reload();
    user = account;
    form.hidden = true;
    $("composer").hidden = true;
    $("notebook").hidden = false;
    $("storage").textContent = user.username;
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
    notes = rows;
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
  async function mutate(note, body, method="PATCH", suffix="") {
    if (busy) return;
    busy = editor.readOnly = $("save").disabled = true;
    try {
      const saved = await api(note ? note.name+suffix : "memos",method,body,note);
      if (method === "DELETE") writeDraft(note);
      notes = notes.filter(n=>n.id !== note?.id);
      if (saved) notes.unshift(normalize(saved));
      if (!note && saved) newest = saved.uid;
      if (note?.id === newest && (!saved || body?.content !== undefined || saved.state !== note.state)) newest = null;
      status("");
      const moved = saved && note && saved.state !== note.state;
      if (detail && detail === note?.id && (moved || !saved)) {
        navigate((saved ? saved.state === "ARCHIVED" : archived) ? "/archived" : "/");
      } else render();
      if (moved) notify(saved.state === "ARCHIVED" ? "Archived" : "Restored");
      return true;
    } catch(err) { status(err.message); }
    finally { busy = editor.readOnly = $("save").disabled = false; }
  }
  function update(note, changes) {
    if (editing === note.id) return status("Finish your current edit first.");
    return mutate(note,changes);
  }
  function node(type, text, cls) {
    const element = document.createElement(type);
    if (text) element.textContent = text;
    if (cls) element.className = cls;
    return element;
  }
  function button(label, action, cls) {
    const b = node("button", label, cls);
    b.onclick = action;
    return b;
  }
  function status(text) { $("status").textContent = text; }
  function filterTag(value) {
    tag = tag === value ? "" : value;
    render();
  }
  // The API supplies a Markdown element tree. Keep text out of HTML sinks.
  function appendBlocks(parent, blocks, memo) {
    for (const block of blocks) {
      if (typeof block === "string") {
        parent.append(block);
        continue;
      }
      const [name, attrs, children] = block;
      const element = node(name);
      for (const [key,value] of Object.entries(attrs)) element.setAttribute(key,value);
      appendBlocks(element, children, memo);
      if (element.matches("a.chip")) {
        element.onclick = event => {
          event.preventDefault();
          filterTag(element.textContent.slice(1));
        };
      } else if (element.matches("input[data-task]")) {
        const index = Number(element.dataset.task);
        element.disabled = memo.archived;
        element.setAttribute("aria-label","Task "+(index+1));
        element.onchange = async () => {
          const checked = element.checked;
          element.disabled = true;
          if (!await mutate(memo,{index,checked},"PATCH","/tasks")) {
            element.checked = !checked;
            element.disabled = memo.archived;
          }
        };
      }
      parent.append(element);
    }
  }

  const inline = templates.querySelector("#inline-editor");
  const field = inline.querySelector("textarea");
  const conflict = inline.querySelector("#draft-conflict");
  const commit = inline.querySelector("#edit-save");
  let original;

  function selectDraft(date, force=false) {
    if (!force && date === calendarDate) return;
    calendarDate = date;
    editor.value = readDraft(null)?.text ?? "";
  }
  function keyFor(note, date=calendarDate) {
    const scope = date ? "new:calendar:"+date : "new:home";
    return "memos.draft.v1:" + user.id + ":" + (note ? "edit:"+note.id : scope);
  }
  function readDraft(note) {
    try {
      const draft = JSON.parse(localStorage.getItem(keyFor(note)));
      return typeof draft?.text === "string" ? draft : null;
    } catch { status("Could not recover the saved draft."); return null; }
  }
  // Memos serializes a final paragraph terminator outside the editable text.
  const editorText = note => (note?.content ?? "").replace(/\n$/, "");
  function writeDraft(note, text, date=calendarDate) {
    if (!user) return;
    try {
      const key = keyFor(note,date);
      if (text === undefined || text === editorText(note)) localStorage.removeItem(key);
      else localStorage.setItem(key,JSON.stringify({text, updated:note?.updateTime}));
    } catch { status("Part of this draft may be lost. Save it before leaving this page."); }
  }
  function closeEdit() {
    writeDraft(original);
    editing = original = null;
    inline.remove();
    field.value = "";
    render();
  }
  function edit(note) {
    if (busy) return;
    if (editing === note.id) return field.focus();
    const saved = readDraft(note);
    editing = note.id;
    original = note;
    field.value = saved?.text ?? editorText(note);
    conflict.hidden = !saved || saved.updated === note.updateTime;
    commit.disabled = !conflict.hidden;
    render();
    field.focus();
  }
  inline.querySelector("#cancel-edit").onclick = () => {
    if (!busy) closeEdit();
  };
  function resolveConflict(useCurrent) {
    if (useCurrent) field.value = editorText(original);
    conflict.hidden = true;
    commit.disabled = false;
    writeDraft(original,field.value);
    field.focus();
  }
  inline.querySelector("#keep-draft").onclick = () => resolveConflict(false);
  inline.querySelector("#use-current").onclick = () => resolveConflict(true);

  function wireEditor(container, input, submit, isEdit) {
    const changed = () => {
      if (!isEdit || conflict.hidden) writeDraft(isEdit ? original : null,input.value);
    };
    input.oninput = changed;
    const tools = container.querySelector(".format-tools");
    container.querySelector(".add-tool").onclick = () => tools.classList.toggle("open");
    document.addEventListener("click", e => {
      if (!container.querySelector(".add-tool").contains(e.target)) tools.classList.remove("open");
    });
    input.onselect = () => tools.classList.toggle("selected", input.selectionStart !== input.selectionEnd);
    input.onblur = () => tools.classList.remove("selected");
    tools.onmousedown = e => e.preventDefault();
    function replaceSelection(from, to, text) {
      input.focus();
      input.setSelectionRange(from, to);
      // setRangeText alone bypasses the textarea's native undo history.
      if (!document.execCommand?.("insertText", false, text)) {
        input.setRangeText(text, from, to, "end");
        changed();
      }
    }
    async function save() {
      if (busy || submit.disabled || (isEdit && !original)) return;
      if (!isEdit && container.hidden) return;
      const submittedDate = calendarDate, submittedRoute = navigation;
      if (!input.value.trim()) return status("Write something before saving.");
      const content = input.value + "\n";
      input.readOnly = true;
      try {
        const payload = {content};
        if (!isEdit && submittedDate) {
          const stamp = new Date(submittedDate+"T12:00:00");
          const now = new Date();
          stamp.setHours(now.getHours(),now.getMinutes(),now.getSeconds(),0);
          payload.createTime = stamp.toISOString();
        }
        if (!await mutate(isEdit ? original : null,payload,isEdit ? "PATCH":"POST")) return;
        if (isEdit) closeEdit();
        else {
          writeDraft(null,undefined,submittedDate);
          if (submittedDate === calendarDate) editor.value = "";
          if (submittedRoute !== navigation || submittedDate !== calendarDate) return;
          if (detail) navigate("/");
          else clear();
          editor.focus();
        }
      } finally { input.readOnly = false; }
    }
    submit.onclick = save;
    const panel = container.querySelector(".link-panel");
    const url = panel.querySelector("input"), unlink = panel.querySelector("button");
    panel.onfocusout = e => {
      if (!panel.contains(e.relatedTarget)) panel.ariaHidden = "true";
    };
    function openLink(start, end, direction) {
      // Restrict changes to a simple inline link at the selection, never an image.
      const links = /(?<!!)\[([^\[\]\n]+)\]\(([^()\s]+)\)/g;
      let current;
      for (const match of input.value.matchAll(links)) {
        if (match.index > start) break;
        if (start >= match.index + 1 && end <= match.index + 1 + match[1].length) {
          current = match;
          break;
        }
      }
      if (!current && start === end) return input.focus();
      const label = current ? current[1] : input.value.slice(start,end);
      const from = current ? current.index : start;
      const to = current ? from + current[0].length : end;
      url.value = current ? current[2] : "";
      unlink.hidden = !current;
      panel.ariaHidden = "false";
      url.focus();
      url.select();
      function finish(href) {
        panel.ariaHidden = "true";
        input.focus();
        if (href === null || (!current && !href)) return;
        const dest = href.replaceAll("(", "%28").replaceAll(")", "%29").replaceAll(" ", "%20");
        replaceSelection(from, to, dest ? "[" + label + "](" + dest + ")" : label);
        const offset = from + (dest ? 1 : 0);
        input.setSelectionRange(offset,offset + label.length,direction);
      }
      unlink.onclick = () => finish("");
      panel.onkeydown = e => {
        if (e.isComposing) return;
        if (e.key === "Escape") finish(null);
        else if (e.key === "Enter" && e.target === url) finish(url.value.trim());
        else return;
        e.preventDefault();
      };
    }
    function listMarker(line) {
      const match = /^( *)(?:(\d{1,9})\. |[-+*] (\[[ xX]\] )?)/.exec(line);
      if (!match) return null;
      const [prefix, indent, number, task] = match;
      const marker = number ? number + ". " : "- ";
      return {
        prefix, indent, marker, task,
        first: number ? "1. " : task ? "- [ ] " : "- ",
        next: number ? (Number(number) + 1) + ". " : task ? "- [ ] " : "- ",
        contentIndent: indent + " ".repeat(marker.length),
      };
    }
    function listKey(tab, shift) {
      const {value, selectionStart:start, selectionEnd:end} = input;
      if (value.slice(start,end).includes("\n")) return false;
      const from = value.slice(0,start).lastIndexOf("\n") + 1;
      const line = value.slice(from,start);
      let item = listMarker(line);
      const continuation = !item;
      if (!item && (tab || !line.startsWith("  "))) return false;
      const previous = value.slice(0,from);
      let fence = "";
      for (const match of previous.matchAll(/^ *(\x60{3,}|~{3,})(.*)$/gm)) {
        if (!fence) fence = match[1];
        else if (match[1].startsWith(fence) && !match[2].trim()) fence = "";
      }
      if (fence) {
        if (tab) return false;
        replaceSelection(start,end,"\n");
        return true;
      }
      function ancestor(limit) {
        let pos = previous.length - 1;
        while (pos > 0) {
          const left = previous.lastIndexOf("\n",pos - 1) + 1;
          const row = previous.slice(left,pos);
          const marker = listMarker(row);
          if (marker && marker.indent.length <= limit) return marker;
          if (!row.trim() || (!marker && !row.startsWith("  "))) break;
          pos = left - 1;
        }
        return null;
      }
      if (continuation) {
        item = ancestor(line.length);
        if (!item || !line.startsWith(item.contentIndent)) return false;
      }
      const {prefix, indent, marker, task} = item;
      const text = line.slice(prefix.length);
      const empty = !continuation && !text.trim() && (end === value.length || value[end] === "\n");
      if (tab || (empty && !shift && indent)) {
        const out = shift || !tab;
        const parent = ancestor(indent.length - (out ? 1 : 0));
        if (!parent || (!out && parent.indent !== indent)) return false;
        const next = out ? parent.indent + parent.next : parent.contentIndent + item.first;
        const updated = task && next.endsWith("[ ] ") ? next.slice(0,-4) + task : next;
        replaceSelection(from,from + prefix.length,updated);
        const delta = updated.length - prefix.length;
        input.setSelectionRange(start + delta,end + delta);
        return true;
      }
      if (empty && !shift) {
        replaceSelection(from,end,from ? "\n" : "");
        return true;
      }
      const normalized = indent + marker + (task || "");
      const rewrite = !continuation && normalized !== prefix;
      const next = shift ? item.contentIndent : indent + item.next;
      replaceSelection(rewrite ? from : start,end,(rewrite ? normalized + text : "") + "\n" + next);
      return true;
    }
    input.onkeydown = e => {
      if (e.isComposing || input.readOnly) return;
      if (!(e.metaKey || e.ctrlKey)) {
        if ((e.key === "Enter" || e.key === "Tab") && !e.altKey) {
          if (listKey(e.key === "Tab", e.shiftKey)) {
            e.preventDefault();
            return;
          }
          if (e.shiftKey || e.key === "Tab") return;
          e.preventDefault();
          replaceSelection(input.selectionStart, input.selectionEnd, "\n\n");
        }
        return;
      }
      if (e.key === "Enter") {
        e.preventDefault();
        if (!e.repeat) save();
      } else if (!e.altKey) {
        const shortcut = (e.metaKey ? "Meta+" : "Control+") + (e.shiftKey ? "Shift+" : "") + e.key.toUpperCase();
        const action = container.querySelector('[aria-keyshortcuts~="' + CSS.escape(shortcut) + '"]');
        if (!action) return;
        e.preventDefault();
        if (!e.repeat) action.click();
      }
    };
    for (const action of container.querySelectorAll("[aria-keyshortcuts], .tag")) {
      action.onclick = () => {
        if (input.readOnly) return;
        const mark = action.value || "#";
        const start = input.selectionStart, end = input.selectionEnd;
        const direction = input.selectionDirection;
        if (action.matches(".link-tool")) return openLink(start,end,direction);
        const selected = input.value.slice(start,end);
        const before = input.value.slice(0,start), after = input.value.slice(end);
        let depth = 0;
        while (before[before.length - depth - 1] === mark[0] && after[depth] === mark[0]) depth++;
        const remove = mark === "*" ? depth % 2 === 1 : mark !== "#" && depth >= mark.length;
        const prefix = mark === "#" && /\S$/.test(before) ? " #" : mark;
        const offset = remove ? -mark.length : prefix.length;
        const body = mark === "#" ? selected : remove
          ? selected.replaceAll(mark + "\n\n" + mark, "\n\n")
          : selected.replaceAll("\n\n", mark + "\n\n" + mark);
        if (remove) replaceSelection(start - mark.length, end + mark.length, body);
        else replaceSelection(start, end, prefix + body + (mark === "#" ? "" : mark));
        input.setSelectionRange(start + offset, start + offset + body.length, direction);
      };
    }
  }
  wireEditor($("composer"),editor,$("save"),false);
  wireEditor(inline,field,commit,true);
  const toast = $("notifications");
  let dismiss;
  function notify(message) {
    clearTimeout(dismiss);
    toast.textContent = message;
    dismiss = setTimeout(() => toast.textContent = "", 4000);
  }

  const dialog = $("delete-dialog");
  const dismissDelete = $("cancel-delete"), remove = $("confirm-delete");
  let pendingDelete;
  dismissDelete.onclick = () => dialog.close();
  dialog.oncancel = event => {
    if (remove.disabled) event.preventDefault();
  };
  dialog.onclose = () => {
    pendingDelete?.trigger.focus();
    pendingDelete = null;
  };
  remove.onclick = async () => {
    if (!pendingDelete || remove.disabled) return;
    dismissDelete.disabled = remove.disabled = true;
    dialog.setAttribute("aria-busy","true");
    try {
      if (await mutate(pendingDelete.note,undefined,"DELETE")) notify("Memo deleted");
    } finally {
      dialog.removeAttribute("aria-busy");
      dismissDelete.disabled = remove.disabled = false;
      dialog.close();
    }
  };
  function confirmDelete(note, trigger) {
    if (busy || pendingDelete) return;
    if (editing === note.id) return status("Finish your current edit first.");
    pendingDelete = {note,trigger};
    dialog.showModal();
  }

  function actions(item,n) {
    const trigger = item.querySelector(".more");
    const menu = item.querySelector(".memo-menu");
    menu.popover = "auto";
    trigger.popoverTargetElement = menu;
    function bind(selector, run) {
      menu.querySelector(selector).onclick = () => {
        menu.hidePopover();
        run();
      };
    }
    if (!n.archived && n.property.hasTaskList) {
      const checked = n.property.hasIncompleteTasks;
      menu.querySelector(checked ? ".uncheck-all" : ".check-all").remove();
      bind(checked ? ".check-all" : ".uncheck-all", () => mutate(n,{checked},"PATCH","/tasks"));
    } else menu.querySelectorAll(".check-all,.uncheck-all").forEach(el=>el.remove());
    if (n.archived) {
      menu.querySelectorAll(".edit,.edit-divider,.pin,.unpin,.archive").forEach(el=>el.remove());
      bind(".restore", () => update(n,{state:"NORMAL"}));
    } else {
      menu.querySelector(".restore").remove();
      menu.querySelector(n.pinned ? ".pin" : ".unpin").remove();
      bind(".edit", () => edit(n));
      bind(n.pinned ? ".unpin" : ".pin", () => update(n,{pinned:!n.pinned}));
      bind(".archive", () => update(n,{state:"ARCHIVED"}));
    }
    bind(".danger", () => confirmDelete(n,trigger));
    bind(".locate", () => locate(n));
    const entries = Array.from(menu.querySelectorAll("button"));
    menu.ontoggle = e => {
      trigger.setAttribute("aria-expanded",String(e.newState === "open"));
      if (e.newState !== "open") return;
      const rect = trigger.getBoundingClientRect();
      menu.style.left = Math.max(8,rect.right-menu.offsetWidth)+"px";
      menu.style.top = (rect.bottom+menu.offsetHeight+8 < innerHeight ?
        rect.bottom+4 : Math.max(8,rect.top-menu.offsetHeight-4))+"px";
      entries[0].focus({preventScroll:true});
    };
    trigger.onkeydown = e => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        menu.showPopover();
      }
    };
    menu.onkeydown = e => {
      const i = entries.indexOf(document.activeElement);
      const next = {ArrowDown:i+1,ArrowUp:i-1,Home:0,End:entries.length-1}[e.key];
      if (next !== undefined) {
        e.preventDefault();
        entries[(next+entries.length)%entries.length].focus();
      }
      if (e.key === "Tab") menu.hidePopover();
    };
  }

  function card(n) {
    const item = clone("article");
    const link = item.querySelector(".timestamp");
    link.href = "/"+n.name;
    const minutes = Math.floor((Date.now() - n.time) / 60000);
    link.title = new Date(n.time).toLocaleString();
    link.textContent = minutes < 1 ? "now" : minutes < 60 ? minutes + "m" : new Date(n.time).toLocaleDateString();
    if (n.id === newest) link.after(node("span","New","new-badge"));
    item.querySelector(".pinned-mark").hidden = !n.pinned || editing === n.id || (archived && !detail);
    if (editing === n.id) {
      item.querySelector("header").hidden = true;
      item.querySelector(".body").hidden = true;
      item.prepend(inline);
    } else actions(item,n);
    appendBlocks(item.querySelector(".body"),n.blocks,n);
    const files = item.querySelector(".files");
    for (const f of n.files) {
      const a = node("a",f.filename);
      a.href = "/api/files/"+f.id;
      a.download = f.filename;
      files.append(a);
    }
    const upload = item.querySelector(".upload");
    if (n.archived || editing === n.id) upload.remove();
    else {
      const input = upload.querySelector("input");
      upload.querySelector("button").onclick = () => input.click();
      input.onchange = () => {
        if (!input.files.length) return;
        const data = new FormData();
        data.append("file",input.files[0]);
        mutate(n,data,"POST","/files");
      };
    }
    return item;
  }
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
      const cell = button(String(date.getDate()), () => {
        day = day === d ? "" : d;
        drawer(false);
        render();
      });
      cell.title = d + " · " + count + (count === 1 ? " memo" : " memos");
      cell.setAttribute("aria-label",cell.title);
      cell.disabled = !count;
      cell.classList.toggle("outside",date.getMonth() !== month.getMonth());
      cell.classList.toggle("today",d === today);
      cell.classList.toggle("selected",day === d);
      grid.append(cell);
      date.setDate(date.getDate()+1);
    } while (date.getMonth() === month.getMonth() || date.getDay() !== 0);
  }
  // Compare UTC strings to retain SQLite's sub-millisecond ordering.
  function descending(a,b) { return a === b ? 0 : a > b ? -1 : 1; }
  function render() {
    const list = notes.filter(n => n.archived === archived && (!detail || n.id===detail));
    const counts = new Map();
    for (const n of list) for (const t of n.tags) counts.set(t,(counts.get(t)||0)+1);
    $("tags").replaceChildren();
    $("tags-title").hidden = !counts.size;
    for (const [t,count] of tagTree ? [...counts].sort() : counts) {
      const b = button(t, () => {drawer(false); filterTag(t); }, tag === t ? "active" : "");
      b.append(node("small",String(count)));
      if (tagTree) {
        b.style.paddingLeft = 8 + 14 * (t.split("/").length - 1) + "px";
        b.firstChild.textContent = t.split("/").pop();
        b.title = t;
      }
      $("tags").append(b);
    }
    $("title").textContent = detail ? "Memo" : archived ? "Archived" : "Home";
    $("views-toggle").textContent = archived ? "Archived" : "Timeline";
    $("composer").hidden = archived;
    $("archive").classList.toggle("active",archived);
    $("home").classList.toggle("active",!archived);
    activity(list);
    const query = search.value.trim().toLowerCase();
    const visible = list.filter(n => (!viewIds || viewIds.has(n.uid)) && (!tag || n.tags.includes(tag)) &&
      (!day || dateKey(n.time) === day) && n.content.toLowerCase().includes(query))
      .sort((a,b) => Number(b.id === newest) - Number(a.id === newest) ||
        Number(b.pinned) - Number(a.pinned) ||
        descending(a.createTime,b.createTime) || descending(a.uid,b.uid));
    const feed = $("feed");
    const calendar = /^\/calendar(?:\/|$)/.test(location.pathname);
    const page = calendar ? ["Calendar", calendarPage] : PAGES[location.pathname];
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
    if (page) {
      $("title").textContent = page[0];
      $("composer").hidden = true;
      return page[1](feed,visible)?.catch(e => status(e.message));
    }
    feed.replaceChildren();
    if (tag || day || query) feed.append(button("Clear filters · "+[tag && "#"+tag,day,query].filter(Boolean).join(" · ")+" ×",clear,"chip"));
    $("export").onclick = () => {
      const a = node("a");
      a.href = URL.createObjectURL(new Blob([visible.map(n=>n.content).join("\n\n---\n\n")],{type:"text/markdown"}));
      a.download = "memos.md";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    if (detail && !list.length) return feed.append(node("p","Memo not found"));
    for (const n of visible) feed.append(card(n));
    if (!visible.length) {
      const empty = clone(".empty");
      empty.querySelector("strong").textContent = list.length ? "No matching memos" : archived ? "Nothing archived" : "Your notebook is empty";
      empty.querySelector("p").textContent = list.length ? "Try clearing your filters." : archived ? "Archived memos will appear here." : "Write your first memo above. Press Ctrl or ⌘ + Enter to save.";
      if (!list.length && !archived) {
        empty.replaceChildren("No memos yet · ", button("Welcome guide", () => {
          empty.textContent = "Write your first memo above. Press Ctrl or ⌘ + Enter to save.";
          editor.focus();
        }));
      }
      feed.append(empty);
    }
  }
  function resetFilters() {
    tag = day = "";
    if (search.value) {
      search.value = "";
      search.dispatchEvent(new Event("input",{bubbles:true}));
    }
  }
  function clear() { viewIds = null; resetFilters(); render(); }
  function route() {
    navigation++;
    drawer(false);
    if (location.pathname !== "/") newest = null;
    if (editing && !busy) {
      editing = original = null;
      inline.remove();
    }
    detail = location.pathname.startsWith("/memos/") ? location.pathname.slice(7) : "";
    archived = location.pathname === "/archived" || !!notes.find(n=>n.id===detail)?.archived;
    if (!$("calendar-view").hidden && /^\/calendar(?:\/|$)/.test(location.pathname)) render();
    else clear();
  }
  function navigate(path) { history.pushState(null,"",path); route(); }
  window.onpopstate = route;
  $("home").onclick = () => navigate("/");
  $("archive").onclick = () => navigate("/archived");
  search.oninput = render;
  $("search-box").addEventListener("click", event => {
    if (event.target.closest("#clear-search")) requestAnimationFrame(() => {
      render();
      search.focus();
    });
  });
  let viewIds = null;
  const narrow = matchMedia("(max-width:767px)");
  let calendarDate = null, calendarRequest = 0, navigation = 0;
  const isoDay = d => [String(d.getFullYear()).padStart(4,"0"),
    String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");
  const calPath = key => "/calendar/"+key.replaceAll("-","/");
  narrow.onchange = () => { if (!$("calendar-view").hidden && user) render(); };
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
    $("cal-panel").hidden = !calendarDate;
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
      cell.tabIndex = key === (calendarDate || model.defaultDate) ? 0 : -1;
      cell.classList.toggle("today",key === today);
      cell.classList.toggle("selected",key === calendarDate);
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
    if (!calendarDate) return;
    $("cal-date").textContent = new Date(calendarDate+"T12:00:00").toLocaleDateString("en-US",
      {weekday:"long",month:"long",day:"numeric"});
    if (!narrow.matches) $("cal-date").append(button("Close",()=>navigate(monthPath)));
    $("composer").hidden = false;
    $("cal-memos").append(...(groups.get(calendarDate)||[]).map(card));
  }
  const viewsPath = () => "users/" + encodeURIComponent(user.username) + "/views";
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
    viewIds = ids;
    render();
    $("title").textContent = view.title;
  }
  let tagTree = false;
  try { tagTree = localStorage.getItem("tag-view-as-tree") === "true"; } catch {}
  $("tag-options").onclick = () => {
    tagTree = !tagTree;
    try { localStorage.setItem("tag-view-as-tree", String(tagTree)); } catch {}
    $("tag-options").setAttribute("aria-pressed", String(tagTree));
    render();
  };
  $("create-view").onclick = () => navigate("/views");
  $("attachments").onclick = () => navigate("/attachments");
  $("map").onclick = () => navigate("/map");
  const PAGES = {"/views":["Views",viewsPage],"/attachments":["Attachments",attachmentsPage],"/map":["Map",mapPage]};
  let editingView = null;
  const viewURL = v => "users/"+v.name.slice(6);
  async function viewsPage(feed) {
    const {memoViews} = await api(viewsPath());
    if (location.pathname !== "/views") return;
    const card = node("div","","view-form"), v = editingView, note = node("p","","form-error");
    const title = node("input"), icon = node("input"), filter = node("textarea");
    title.id = "view-title"; title.placeholder = "Pinned, Recent memos, Work"; title.value = v?.title || "";
    icon.id = "view-icon"; icon.placeholder = "Emoji (optional)"; icon.value = v?.icon?.emoji || "";
    filter.id = "view-filter"; filter.placeholder = 'pinned && tag in ["work"]'; filter.value = v?.filter || "";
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
    const actions = node("div","","form-actions");
    actions.append(button("Cancel", () => { editingView = null; navigate("/"); }),
      button("Validate", () => send(true)), button("Save", () => send(false), "primary"));
    const label = (text,input) => { const l = node("label",text); l.append(input); return l; };
    card.append(node("h2",v ? "Edit view" : "Create view"), label("Title",title), label("Icon",icon), label("Filter",filter), note, actions);
    const examples = node("div","","view-form");
    examples.append(node("h2","Expression examples"), ...[["Pinned","pinned"],["Tagged work",'"work" in tags'],
      ["Last 24 hours",'created_ts >= now - duration("24h")'],["Has tasks","has_task_list"]]
      .map(([name,code]) => button(name+" · "+code, () => { filter.value = code; title.value ||= name; }, "example")));
    const manage = node("div","","view-form");
    manage.append(node("h2","Manage"), ...memoViews.map(view => {
      const row = node("div","","view-row");
      row.append(button((view.icon?.emoji||"")+" "+view.title, () => { editingView = view; render(); }),
        button("Delete", () => confirm("Delete view “"+view.title+"”?") &&
          api(viewURL(view),"DELETE").then(async () => { editingView = null; await loadViews(); render(); }).catch(e => status(e.message))));
      return row;
    }));
    feed.replaceChildren(node("h1","Views"), card, examples, ...(memoViews.length ? [manage] : []));
  }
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
  async function mapPage() {
    const {locations} = await api("locations");
    if (location.pathname !== "/map") return;
    drawMap(locations);
    if (!locations.length && !picking) {
      const empty = node("div","","map-empty");
      empty.append(node("strong","No memos with a location yet"), node("span","Add a location to a memo to see it here."));
      document.querySelector(".memo-map").append(empty);
    }
  }
  // Static Web Mercator tiles: no library, so the Trusted Types policy stays strict.
  function drawMap(points, zoom, at) {
    const world = (p, z) => {
      const s = Math.sin(Math.max(-85,Math.min(85,p.latitude))*Math.PI/180);
      return [(p.longitude+180)/360*256*2**z, (.5-Math.log((1+s)/(1-s))/(4*Math.PI))*256*2**z];
    };
    const box = node("div","","memo-map");
    $("feed").replaceChildren(box);
    const w = box.clientWidth, h = box.clientHeight;
    const span = (z,i) => { const v = points.map(p=>world(p,z)[i]); return [Math.min(...v),Math.max(...v)]; };
    if (zoom === undefined) {
      zoom = points.length ? 12 : 1;
      while (zoom > 1 && [w,h].some((size,i) => span(zoom,i)[1]-span(zoom,i)[0] > size-40)) zoom--;
    }
    const centre = at ? world(at,zoom) : points.length ? [0,1].map(i => (span(zoom,i)[0]+span(zoom,i)[1])/2) : [128*2**zoom,128*2**zoom];
    const left = centre[0]-w/2, top = centre[1]-h/2, count = 2**zoom;
    const place = (el,x,y) => { el.style.left = x-left+"px"; el.style.top = y-top+"px"; box.append(el); };
    for (let x = Math.floor(left/256); x*256 < left+w; x++)
      for (let y = Math.max(0,Math.floor(top/256)); y < count && y*256 < top+h; y++) {
        const tile = node("img","","map-tile");
        tile.alt = "";
        tile.onerror = () => tile.remove();
        tile.referrerPolicy = "origin";
        tile.src = `https://tile.openstreetmap.org/${zoom}/${(x%count+count)%count}/${y}.png`;
        place(tile,x*256,y*256);
      }
    const unworld = (x,y) => ({longitude:((x/(256*count)*360)%360+360)%360-180,
      latitude:Math.atan(Math.sinh(Math.PI*(1-2*y/(256*count))))*180/Math.PI});
    const cells = new Map();
    for (const p of points) {
      const key = world(p,zoom).map(v => Math.floor(v/40)).join();
      cells.set(key,[...(cells.get(key)||[]),p]);
    }
    for (const group of cells.values()) {
      const one = group.length === 1;
      const pin = button(one ? "" : String(group.length), () => one ? navigate("/memos/"+group[0].uid) :
        drawMap(points,Math.min(18,zoom+2),group[0]), one ? "map-pin" : "map-pin cluster");
      pin.title = pin.ariaLabel = one ? group[0].content : group.length+" memos";
      place(pin,...world(group[0],zoom));
    }
    let from = null;
    box.onpointerdown = e => { if (!e.target.closest("button")) { from = [e.clientX,e.clientY]; box.setPointerCapture(e.pointerId); } };
    box.onpointerup = async e => {
      if (!from) return;
      const dx = e.clientX-from[0], dy = e.clientY-from[1];
      from = null;
      if (Math.abs(dx)+Math.abs(dy) > 4) return drawMap(points,zoom,unworld(centre[0]-dx,centre[1]-dy));
      if (!picking) return;
      const r = box.getBoundingClientRect(), id = picking;
      picking = null;
      try { await api("locations/"+id,"PUT",unworld(left+e.clientX-r.left,top+e.clientY-r.top)); status("Location saved"); render(); }
      catch (err) { status(err.message); }
    };
    const controls = node("div","","map-zoom");
    const here = () => unworld(...centre);
    controls.append(button("+", () => drawMap(points,Math.min(18,zoom+1),here())),
      button("−", () => drawMap(points,Math.max(1,zoom-1),here())),
      button("◎", () => navigator.geolocation.getCurrentPosition(
        p => drawMap(points,13,p.coords), () => status("Location unavailable"))));
    controls.lastChild.ariaLabel = "Locate me";
    box.append(controls, node("small",picking ? "Click the map to set the location" : "© OpenStreetMap contributors","map-credit"));
  }
  let picking = null;
  function locate(n) { picking = n.uid; navigate("/map"); }
  api("session").then(start).catch(err=>{
    if (!user) form.hidden = false;
    message.textContent = err.message === "Sign in to continue" || !user ? "" : err.message;
    status(err.message);
  });
});
