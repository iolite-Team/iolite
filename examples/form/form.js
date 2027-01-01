  let name = state("")
  let sent = state(false)
  let errors = state([])
  function submit(event) {
    event.preventDefault()
  }

// iol event bindings
document.querySelectorAll("form")[0].addEventListener("submit", submit);
