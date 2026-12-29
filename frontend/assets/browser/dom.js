export const $ = id => document.getElementById(id);
export function node(type, text, cls) {
  const element = document.createElement(type);
  if (text) element.textContent = text;
  if (cls) element.className = cls;
  return element;
}
export function button(label, action, cls) {
  const b = node("button", label, cls);
  b.onclick = action;
  return b;
}
export function status(text) { $("status").textContent = text; }
const toast = $("notifications");
let dismiss;
export function notify(message) {
  clearTimeout(dismiss);
  toast.textContent = message;
  dismiss = setTimeout(() => toast.textContent = "", 4000);
}
