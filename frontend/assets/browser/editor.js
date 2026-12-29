import { $, status } from "./dom.js";

import { bindFormatting } from "./formatting.js";

export function createEditor({ state, templates, editor, render, navigate, clear, mutate }) {
  const inline = templates.querySelector("#inline-editor");
  const field = inline.querySelector("textarea");
  const conflict = inline.querySelector("#draft-conflict");
  const commit = inline.querySelector("#edit-save");
  let original;

  function selectDraft(date, force=false) {
    if (!force && date === state.calendarDate) return;
    state.calendarDate = date;
    editor.value = readDraft(null)?.text ?? "";
  }
  function keyFor(note, date=state.calendarDate) {
    const scope = date ? "new:calendar:"+date : "new:home";
    return "memos.draft.v1:" + state.user.id + ":" + (note ? "edit:"+note.id : scope);
  }
  function readDraft(note) {
    try {
      const draft = JSON.parse(localStorage.getItem(keyFor(note)));
      return typeof draft?.text === "string" ? draft : null;
    } catch { status("Could not recover the saved draft."); return null; }
  }
  // Memos serializes a final paragraph terminator outside the editable text.
  const editorText = note => (note?.content ?? "").replace(/\n$/, "");
  function writeDraft(note, text, date=state.calendarDate) {
    if (!state.user) return;
    try {
      const key = keyFor(note,date);
      if (text === undefined || text === editorText(note)) localStorage.removeItem(key);
      else localStorage.setItem(key,JSON.stringify({text, updated:note?.updateTime}));
    } catch { status("Part of this draft may be lost. Save it before leaving this page."); }
  }
  function closeEdit() {
    writeDraft(original);
    state.editing = original = null;
    inline.remove();
    field.value = "";
    render();
  }
  function edit(note) {
    if (state.busy) return;
    if (state.editing === note.id) return field.focus();
    const saved = readDraft(note);
    state.editing = note.id;
    original = note;
    field.value = saved?.text ?? editorText(note);
    conflict.hidden = !saved || saved.updated === note.updateTime;
    commit.disabled = !conflict.hidden;
    render();
    field.focus();
  }
  inline.querySelector("#cancel-edit").onclick = () => {
    if (!state.busy) closeEdit();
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
    async function save() {
      if (state.busy || submit.disabled || (isEdit && !original)) return;
      if (!isEdit && container.hidden) return;
      const submittedDate = state.calendarDate, submittedRoute = state.navigation;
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
          if (submittedDate === state.calendarDate) editor.value = "";
          if (submittedRoute !== state.navigation || submittedDate !== state.calendarDate) return;
          if (state.detail) navigate("/");
          else clear();
          editor.focus();
        }
      } finally { input.readOnly = false; }
    }
    submit.onclick = save;
    bindFormatting(container, input, changed, save);
  }
  wireEditor($("composer"),editor,$("save"),false);
  wireEditor(inline,field,commit,true);
  function detachEdit() {
    state.editing = original = null;
    inline.remove();
  }
  return { inline, edit, detachEdit, selectDraft, writeDraft };
}
