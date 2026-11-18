// tests/drawn/charts: the HTML page's mystery widget, as plain as a widget is
// (its drawn form, for a headset, is widgets/mystery.drawn.json where there is one)
export function mount(el, props, send) { el.textContent = 'mystery ' + JSON.stringify(props).length; el.onclick = () => send('pick', 'mystery'); }
export function update(el, props) { el.textContent = 'mystery ' + JSON.stringify(props).length; }
