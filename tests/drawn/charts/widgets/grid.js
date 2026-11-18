// tests/drawn/charts: the HTML page's grid widget, as plain as a widget is
// (its drawn form, for a headset, is widgets/grid.drawn.json where there is one)
export function mount(el, props, send) { el.textContent = 'grid ' + JSON.stringify(props).length; el.onclick = () => send('pick', 'grid'); }
export function update(el, props) { el.textContent = 'grid ' + JSON.stringify(props).length; }
