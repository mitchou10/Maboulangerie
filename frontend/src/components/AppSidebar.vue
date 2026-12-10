<script setup lang="ts">
// Barre latérale : navigation principale en haut, profil (façon MilleFeuille) en bas, avec un
// menu qui s'ouvre au-dessus : profil, administration globale (admins plateforme seulement), à
// propos (versions et état du backend) et déconnexion.
import { onBeforeUnmount, onMounted, ref } from "vue";
import { RouterLink, useRouter } from "vue-router";

import AboutModal from "@/components/AboutModal.vue";
import { useAuth } from "@/composables/useAuth";

const router = useRouter();
const { userName, profile, isAdmin, logout } = useAuth();

const STORAGE_KEY = "sidebar-collapsed";

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

const collapsed = ref(readCollapsed());

function toggleCollapsed() {
  collapsed.value = !collapsed.value;
  closeMenu();
  try {
    localStorage.setItem(STORAGE_KEY, collapsed.value ? "1" : "0");
  } catch {
    // Storage unavailable (private mode): the state just isn't remembered.
  }
}

const menuOpen = ref(false);
const aboutOpen = ref(false);
const wrapper = ref<HTMLElement>();

function toggleMenu() {
  menuOpen.value = !menuOpen.value;
}

function closeMenu() {
  menuOpen.value = false;
}

function onDocumentClick(event: MouseEvent) {
  if (wrapper.value && !wrapper.value.contains(event.target as Node)) closeMenu();
}

onMounted(() => document.addEventListener("click", onDocumentClick));
onBeforeUnmount(() => document.removeEventListener("click", onDocumentClick));

function goProfile() {
  closeMenu();
  router.push({ name: "profile" });
}

function goAdministration() {
  closeMenu();
  router.push({ name: "administration-groups" });
}

function openAbout() {
  closeMenu();
  aboutOpen.value = true;
}

async function onLogout() {
  closeMenu();
  await logout();
}

function initials(name: string): string {
  return name
    .split(" ")
    .filter(Boolean)
    .map((part) => part.charAt(0))
    .slice(0, 2)
    .join("")
    .toUpperCase();
}
</script>

<template>
  <aside class="app-sidebar" :class="{ 'app-sidebar--collapsed': collapsed }" aria-label="Barre latérale">
    <button
      type="button"
      class="app-sidebar__collapse"
      :aria-label="collapsed ? 'Déplier la barre latérale' : 'Replier la barre latérale'"
      :aria-expanded="!collapsed"
      :title="collapsed ? 'Déplier' : 'Replier'"
      @click="toggleCollapsed"
    >
      <span :class="collapsed ? 'fr-icon-arrow-right-s-line' : 'fr-icon-arrow-left-s-line'" aria-hidden="true" />
    </button>
    <nav class="app-sidebar__nav" aria-label="Navigation principale">
      <RouterLink to="/" title="Accueil" class="app-sidebar__nav-item" active-class="app-sidebar__nav-item--active">
        <span class="fr-icon-home-4-line" aria-hidden="true" />
        <span class="app-sidebar__label">Accueil</span>
      </RouterLink>
      <RouterLink to="/groupes" title="Groupes" class="app-sidebar__nav-item" active-class="app-sidebar__nav-item--active">
        <span class="fr-icon-team-line" aria-hidden="true" />
        <span class="app-sidebar__label">Groupes</span>
      </RouterLink>
      <RouterLink to="/services" title="Services" class="app-sidebar__nav-item" active-class="app-sidebar__nav-item--active">
        <span class="fr-icon-server-line" aria-hidden="true" />
        <span class="app-sidebar__label">Services</span>
      </RouterLink>
      <RouterLink to="/taches/tableau-de-bord" title="Tâches" class="app-sidebar__nav-item" active-class="app-sidebar__nav-item--active">
        <span class="fr-icon-list-check" aria-hidden="true" />
        <span class="app-sidebar__label">Tâches</span>
      </RouterLink>
      <RouterLink to="/cles-api" title="Clés d'API" class="app-sidebar__nav-item" active-class="app-sidebar__nav-item--active">
        <span class="fr-icon-lock-line" aria-hidden="true" />
        <span class="app-sidebar__label">Clés d'API</span>
      </RouterLink>
      <RouterLink to="/tutoriels" title="Tutoriels" class="app-sidebar__nav-item" active-class="app-sidebar__nav-item--active">
        <span class="fr-icon-book-2-line" aria-hidden="true" />
        <span class="app-sidebar__label">Tutoriels</span>
      </RouterLink>
    </nav>

    <div ref="wrapper" class="app-sidebar__profile">
      <div v-if="menuOpen" class="app-sidebar__menu" role="menu">
        <div class="app-sidebar__menu-header">
          <span class="app-sidebar__menu-name">{{ userName }}</span>
          <span v-if="profile?.email" class="app-sidebar__menu-email">{{ profile.email }}</span>
        </div>

        <button type="button" class="app-sidebar__menu-item" role="menuitem" @click="goProfile">
          <span class="fr-icon-user-line" aria-hidden="true" />
          <span>Mon profil</span>
        </button>

        <button
          v-if="isAdmin"
          type="button"
          class="app-sidebar__menu-item"
          role="menuitem"
          @click="goAdministration"
        >
          <span class="fr-icon-admin-line" aria-hidden="true" />
          <span>Administration</span>
        </button>

        <button type="button" class="app-sidebar__menu-item" role="menuitem" @click="openAbout">
          <span class="fr-icon-information-line" aria-hidden="true" />
          <span>À propos</span>
        </button>

        <button
          type="button"
          class="app-sidebar__menu-item app-sidebar__menu-item--danger"
          role="menuitem"
          @click="onLogout"
        >
          <span class="fr-icon-logout-box-r-line" aria-hidden="true" />
          <span>Se déconnecter</span>
        </button>
      </div>

      <button type="button" class="app-sidebar__trigger" :aria-expanded="menuOpen" @click="toggleMenu">
        <span class="app-sidebar__avatar" aria-hidden="true">{{ initials(userName) }}</span>
        <span class="app-sidebar__name app-sidebar__label">{{ userName }}</span>
        <span :class="menuOpen ? 'fr-icon-arrow-up-s-line' : 'fr-icon-arrow-down-s-line'" aria-hidden="true" />
      </button>
    </div>

    <AboutModal :opened="aboutOpen" @close="aboutOpen = false" />
  </aside>
</template>

<style scoped>
.app-sidebar {
  display: flex;
  flex-direction: column;
  width: 260px;
  flex-shrink: 0;
  padding: 0.75rem;
  background: var(--background-alt-grey);
  border-right: 1px solid var(--border-default-grey);
  box-sizing: border-box;
}

.app-sidebar--collapsed {
  width: 64px;
}

.app-sidebar--collapsed .app-sidebar__label,
.app-sidebar--collapsed .app-sidebar__trigger > span:last-child {
  display: none;
}

.app-sidebar--collapsed .app-sidebar__nav-item,
.app-sidebar--collapsed .app-sidebar__trigger {
  justify-content: center;
  padding-left: 0;
  padding-right: 0;
}

/* Replié, le menu du profil déborde de la barre : il garde une largeur lisible. */
.app-sidebar--collapsed .app-sidebar__menu {
  right: auto;
  min-width: 14rem;
}

.app-sidebar__collapse {
  display: flex;
  align-items: center;
  justify-content: center;
  align-self: flex-end;
  width: 1.75rem;
  height: 1.75rem;
  margin-bottom: 0.5rem;
  padding: 0;
  border: none;
  border-radius: 0.375rem;
  background: transparent;
  color: var(--text-mention-grey);
  cursor: pointer;
}

.app-sidebar__collapse:hover {
  background: var(--background-alt-grey-hover);
}

.app-sidebar--collapsed .app-sidebar__collapse {
  align-self: center;
}

.app-sidebar__nav {
  display: flex;
  flex-direction: column;
  gap: 0.125rem;
  flex: 1;
}

.app-sidebar__nav-item {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  padding: 0.625rem 0.75rem;
  border-radius: 0.5rem;
  color: var(--text-default-grey);
  text-decoration: none;
  font-size: 0.875rem;
}

.app-sidebar__nav-item:hover {
  background: var(--background-alt-grey-hover);
}

.app-sidebar__nav-item--active {
  background: var(--background-action-low-blue-france);
  color: var(--text-active-blue-france);
  font-weight: 600;
}

.app-sidebar__profile {
  position: relative;
  flex-shrink: 0;
  border-top: 1px solid var(--border-default-grey);
  padding-top: 0.5rem;
}

.app-sidebar__menu {
  position: absolute;
  bottom: 100%;
  left: 0;
  right: 0;
  margin-bottom: 0.5rem;
  padding: 0.25rem;
  background: var(--background-default-grey);
  border: 1px solid var(--border-default-grey);
  border-radius: 0.5rem;
  box-shadow: var(--overlap-shadow);
  z-index: 10;
}

.app-sidebar__menu-header {
  display: flex;
  flex-direction: column;
  gap: 0.125rem;
  padding: 0.625rem 0.75rem 0.5rem;
  border-bottom: 1px solid var(--border-default-grey);
  margin-bottom: 0.25rem;
}

.app-sidebar__menu-name {
  font-size: 0.875rem;
  font-weight: 600;
}

.app-sidebar__menu-email {
  font-size: 0.75rem;
  color: var(--text-mention-grey);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.app-sidebar__menu-item {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  width: 100%;
  text-align: left;
  padding: 0.625rem 0.75rem;
  border: none;
  border-radius: 0.375rem;
  background: transparent;
  color: var(--text-default-grey);
  cursor: pointer;
  font-size: 0.875rem;
  font-family: inherit;
}

.app-sidebar__menu-item:hover {
  background: var(--background-alt-grey-hover);
}

.app-sidebar__menu-item--danger {
  color: var(--text-default-error);
}

.app-sidebar__trigger {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
  padding: 0.625rem 0.75rem;
  border: none;
  border-radius: 0.5rem;
  background: none;
  color: var(--text-default-grey);
  cursor: pointer;
  text-align: left;
  font-family: inherit;
}

.app-sidebar__trigger:hover {
  background: var(--background-alt-grey-hover);
}

.app-sidebar__avatar {
  flex-shrink: 0;
  width: 1.75rem;
  height: 1.75rem;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--text-inverted-blue-france);
  background: var(--background-action-high-blue-france);
}

.app-sidebar__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.875rem;
  font-weight: 500;
}
</style>
