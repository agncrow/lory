// tests/drawn/charts: the HTML page's chart widget, as plain as a widget is
// (its drawn form, for a headset, is widgets/chart.drawn.json where there is one)
export function mount(el, props, send) { el.textContent = 'chart ' + JSON.stringify(props).length; el.onclick = () => send('pick', 'chart'); }
export function update(el, props) { el.textContent = 'chart ' + JSON.stringify(props).length; }
