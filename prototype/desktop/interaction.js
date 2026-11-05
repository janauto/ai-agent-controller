// Initial prototype thresholds; validate on real hardware before freezing them.
export const TIMING = {right:240, voice:300, draw:180, double:300};
export function direction(dx,dy,deadZone=54) {
  if(Math.hypot(dx,dy)<deadZone) return null;
  // Ambiguous diagonal movement stays unselected instead of choosing by noise.
  if(Math.abs(Math.abs(dx)-Math.abs(dy)) < Math.max(Math.abs(dx),Math.abs(dy))*.18) return null;
  return Math.abs(dx)>Math.abs(dy) ? (dx<0?'left':'right') : (dy<0?'up':'down');
}
export function bounds(points) {
  if(points.length<5) return null;
  const xs=points.map(p=>p.x), ys=points.map(p=>p.y);
  const box={x:Math.min(...xs),y:Math.min(...ys),right:Math.max(...xs),bottom:Math.max(...ys)};
  return box.right-box.x<24 || box.bottom-box.y<20 ? null : box;
}
export function intersects(a,b) {
  return a.x<b.right && a.right>b.x && a.y<b.bottom && a.bottom>b.y;
}
