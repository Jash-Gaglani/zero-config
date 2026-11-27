import { create } from 'zustand'
import { persist } from 'zustand/middleware'

interface IdentityState {
  aid: string | null
  setAid: (aid: string) => void
  clear: () => void
  clearAid: () => void  // alias for clear — used by B's governance components
}

export const useIdentityStore = create<IdentityState>()(
  persist(
    (set) => ({
      aid: null,
      setAid: (aid: string) => {
        set({ aid })
        // Reset all queries so every view refetches as the new user (bell poll included)
        import('../App').then(({ queryClient }) => queryClient.resetQueries())
      },
      clear: () => set({ aid: null }),
      clearAid: () => set({ aid: null }),
    }),
    { name: 'aid' }
  )
)

// Named alias used by B's governance hooks
export const useIdentity = useIdentityStore
