props title = "Users"

<h1>{title}
<ul>
  #for user in users
    <li key={user.id}>{user.name}
#if users.length == 0
  <p>No users yet
#else
  <p>{users.length} users

<style>
  li { margin: .25rem 0; }
</style>

<script>
  let users = state([])
  effect(() => {
    fetch("/api/users")
      .then((response) => response.json())
      .then((data) => { users = data })
  })
</script>
