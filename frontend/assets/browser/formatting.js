export function bindFormatting(container, input, changed, save) {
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
