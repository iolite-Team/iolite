props title = "Todo list"

<h1>{title}
<form onsubmit={add}>
  <input placeholder="Add a task" name="task">
  <button type="submit">Add

#for item, idx in items
  <li key={item.id}>{item.text}

#if items.length == 0
  <p>No items yet
#else
  <p>{items.length} items

<style>
  li { margin: .25rem 0; }
  button { padding: .25rem .5rem; }
</style>

<script>
  let items = state([])
  function add(event) {
    event.preventDefault()
  }
</script>
