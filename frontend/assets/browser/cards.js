import { $, node, status, notify } from "./dom.js";

export function createCards({ state, clone, inline, edit, mutate, update, filterTag, locate }) {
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
    if (state.busy || pendingDelete) return;
    if (state.editing === note.id) return status("Finish your current edit first.");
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
    if (n.id === state.newest) link.after(node("span","New","new-badge"));
    item.querySelector(".pinned-mark").hidden = !n.pinned || state.editing === n.id || (state.archived && !state.detail);
    if (state.editing === n.id) {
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
    if (n.archived || state.editing === n.id) upload.remove();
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
  return card;
}
