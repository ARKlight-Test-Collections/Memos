import { $, node, button, status } from "./dom.js";

export function createMap({ api, navigate, render }) {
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
  return { locate, mapPage };
}
