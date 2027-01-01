  let users = state([])
  effect(() => {
    fetch("/api/users")
      .then((response) => response.json())
      .then((data) => { users = data })
  })
