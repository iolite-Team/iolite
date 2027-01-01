props title = "Contact form"

<h1>{title}
<form onsubmit={submit}>
  <label for="name">Name
  <input id="name" name="name" placeholder="Your name">
  <label for="email">Email
  <input id="email" name="email" placeholder="Your email">
  <button type="submit">Send

#if sent
  <p>Thanks, {name}!
#else
  <p>{errors.length} errors

<style>
  label { display: block; margin: .5rem 0; }
  button { padding: .25rem .5rem; }
</style>

<script>
  let name = state("")
  let sent = state(false)
  let errors = state([])
  function submit(event) {
    event.preventDefault()
  }
</script>
