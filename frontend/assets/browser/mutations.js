import { $, status, notify } from "./dom.js";

export function createMutations({ state, api, normalize, editor, writeDraft, navigate, render }) {
  async function mutate(note, body, method="PATCH", suffix="") {
    if (state.busy) return;
    state.busy = editor.readOnly = $("save").disabled = true;
    try {
      const saved = await api(note ? note.name+suffix : "memos",method,body,note);
      if (method === "DELETE") writeDraft(note);
      state.notes = state.notes.filter(n=>n.id !== note?.id);
      if (saved) state.notes.unshift(normalize(saved));
      if (!note && saved) state.newest = saved.uid;
      if (note?.id === state.newest && (!saved || body?.content !== undefined || saved.state !== note.state)) state.newest = null;
      status("");
      const moved = saved && note && saved.state !== note.state;
      if (state.detail && state.detail === note?.id && (moved || !saved)) {
        navigate((saved ? saved.state === "ARCHIVED" : state.archived) ? "/archived" : "/");
      } else render();
      if (moved) notify(saved.state === "ARCHIVED" ? "Archived" : "Restored");
      return true;
    } catch(err) { status(err.message); }
    finally { state.busy = editor.readOnly = $("save").disabled = false; }
  }
  function update(note, changes) {
    if (state.editing === note.id) return status("Finish your current edit first.");
    return mutate(note,changes);
  }
  return { mutate, update };
}
