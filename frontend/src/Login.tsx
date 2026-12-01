import { useEffect, useState } from 'react'
import { signIn, whoAmI, type LinkState, type User } from './backend'

// The player's account. Its password is public: seed.py prints it and the TryHackMe room lists it.
const PLAYER = 'rookie'

/** Signs the player in as the crew account as soon as the backend is up, and shows who is signed in. */
export function Login({ link }: { link: LinkState }) {
  const [user, setUser] = useState<User | null | undefined>()   // undefined: not tried yet, null: failed
  const online = link === 'online'

  useEffect(() => {
    if (!online) { setUser(undefined); return }
    let alive = true
    // Keep an existing session (also after a refresh); only sign in when there is none.
    whoAmI().then(async current => {
      const result = current ?? await signIn(PLAYER, PLAYER)
      if (alive) setUser(typeof result === 'string' ? null : result)
    })
    return () => { alive = false }
  }, [online])

  return (
    <p role="status" className="mb-3 flex justify-between border-b border-white/10 pb-3 text-[10px] tracking-[.3em] text-white/50">
      <span>CREW</span>
      {user
        ? <span className="text-amber-200">{user.username.toUpperCase()} · {user.role.toUpperCase()}</span>
        : <span className="text-amber-300/80">{!online ? 'NOT SIGNED IN' : user === null ? 'SIGN-IN FAILED' : 'SIGNING IN'}</span>}
    </p>
  )
}
