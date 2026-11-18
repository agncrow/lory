// tests/drawn/charts: the HTML page's notes widget, as plain as a widget is
// (its drawn form, for a headset, is widgets/notes.drawn.json where there is one)
export function mount(el, props, send) { el.textContent = 'notes ' + JSON.stringify(props).length; el.onclick = () => send('pick', 'notes'); }
export function update(el, props) { el.textContent = 'notes ' + JSON.stringify(props).length; }
