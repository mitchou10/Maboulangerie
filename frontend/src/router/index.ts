import { createRouter, createWebHistory } from "vue-router";

import { useAuth } from "@/composables/useAuth";

declare module "vue-router" {
  interface RouteMeta {
    requiresAuth?: boolean;
    requiresAdmin?: boolean;
  }
}

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "home", component: () => import("@/pages/HomePage.vue") },
    {
      path: "/groupes",
      name: "groups",
      component: () => import("@/pages/GroupsPage.vue"),
      meta: { requiresAuth: true },
    },
    {
      path: "/services",
      name: "services",
      component: () => import("@/pages/ServicesPage.vue"),
      meta: { requiresAuth: true },
    },
    {
      path: "/taches",
      name: "tasks",
      component: () => import("@/pages/TasksPage.vue"),
      meta: { requiresAuth: true },
    },
    {
      path: "/taches/tableau-de-bord",
      name: "tasks-dashboard",
      component: () => import("@/pages/TasksDashboardPage.vue"),
      meta: { requiresAuth: true },
    },
    {
      path: "/profil",
      name: "profile",
      component: () => import("@/pages/ProfilePage.vue"),
      meta: { requiresAuth: true },
    },
    // Sans connexion requise : un tutoriel doit pouvoir se lire avant d'avoir un compte.
    { path: "/tutoriels", name: "tutorials", component: () => import("@/pages/TutorialsPage.vue") },
    {
      path: "/cles-api",
      name: "api-keys",
      component: () => import("@/pages/ApiKeysPage.vue"),
      meta: { requiresAuth: true },
    },
    {
      path: "/administration",
      component: () => import("@/pages/AdministrationPage.vue"),
      meta: { requiresAuth: true, requiresAdmin: true },
      redirect: { name: "administration-groups" },
      children: [
        {
          path: "groupes",
          name: "administration-groups",
          component: () => import("@/pages/administration/AdministrationGroupsTab.vue"),
        },
        {
          path: "services",
          name: "administration-services",
          component: () => import("@/pages/administration/AdministrationServicesTab.vue"),
        },
        {
          path: "cles",
          name: "administration-keys",
          component: () => import("@/pages/administration/AdministrationKeysTab.vue"),
        },
      ],
    },
  ],
});

// main.ts awaits the initial fetchProfile() before mounting the app, so isAuthenticated/isAdmin
// already reflect the real session by the time this guard runs for the first navigation.
router.beforeEach((to) => {
  const { isAuthenticated, isAdmin } = useAuth();
  if (to.meta.requiresAuth && !isAuthenticated.value) return { name: "home" };
  if (to.meta.requiresAdmin && !isAdmin.value) return { name: "home" };
  return true;
});
