import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export type ColorMode = 'light' | 'dark';

interface UiState {
  mode: ColorMode;
  sidebarExpanded: boolean;
  mobileSidebarOpen: boolean;
  toggleMode: () => void;
  toggleSidebar: () => void;
  openMobileSidebar: () => void;
  closeMobileSidebar: () => void;
}

export const useUiStore = create<UiState>()(
  persist(
    (set) => ({
      mode: 'light',
      sidebarExpanded: true,
      mobileSidebarOpen: false,
      toggleMode: () => set((state) => ({ mode: state.mode === 'light' ? 'dark' : 'light' })),
      toggleSidebar: () => set((state) => ({ sidebarExpanded: !state.sidebarExpanded })),
      openMobileSidebar: () => set({ mobileSidebarOpen: true }),
      closeMobileSidebar: () => set({ mobileSidebarOpen: false }),
    }),
    {
      name: 'royalmarket-admin-ui',
      partialize: ({ mode, sidebarExpanded }) => ({ mode, sidebarExpanded }),
    },
  ),
);
