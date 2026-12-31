import TodoItem from "./TodoItem.iol"
import { theme } from './theme.iol#css'

props title = "Counter", start = 0, enabled = true

// markup starts here
<h1 class="title" data-id="main">{title}
<p>Count: {count}
<button onclick={() => count++} disabled>+1
<input value={name}>
<TodoItem key={item.id} label="hello" count={42} {...props}>
  <span slot="label">{item.text}

#if items.length == 0
  <p>No items yet
#else
  <p>{items.length} items

#for item, idx in items
  <li data-index={idx}>{item.name}

#html rawHtml

<style>
  /* card styles */
  .card { padding: 1rem; color: red; }
  button { border-radius: 0.5rem; }
</style>

<script>
  // counter state
  export let count = state(0)
  export const doubled = derived(() => count * 2)
  const el = ref(null)
  function increment(step = 1) { count += step }
  effect(() => { document.title = `${title}: ${count}` })
  /* block comment */
</script>
