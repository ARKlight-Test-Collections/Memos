const SVG_NS = "http://www.w3.org/2000/svg";
const daySquare = (x, y) => `M${x + 1} ${y}h8q1 0 1 1v8q0 1-1 1h-8q-1 0-1-1v-8q0-1 1-1z`;

export function heatmap(item, key, groups, today) {
  let empty = "", active = "", current = "";
  let count = 0, height = 0;
  for (const [cell, day] of item.weeks.flat().entries()) {
    if (!day.startsWith(key)) continue;
    const x = (cell % 7) * 12;
    const y = Math.floor(cell / 7) * 12;
    height = y + 12;
    const total = groups.get(day)?.length ?? 0;
    count += total;
    if (day === today) current = daySquare(x, y);
    else if (total) active += daySquare(x, y);
    else empty += `M${x + 3} ${y + 5}a2 2 0 1 0 4 0a2 2 0 1 0 -4 0`;
  }

  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("width", "84");
  svg.setAttribute("height", String(height));
  svg.setAttribute("viewBox", `0 0 84 ${height}`);
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "mini-days");

  function addPath(d, fill) {
    const path = document.createElementNS(SVG_NS, "path");
    path.setAttribute("d", d);
    path.setAttribute("fill", fill);
    svg.append(path);
  }
  addPath(empty, "var(--mu-edge)");
  addPath(active, "var(--mu-text-secondary)");
  if (current) addPath(current, "var(--mu-primary)");
  return {svg, count};
}
