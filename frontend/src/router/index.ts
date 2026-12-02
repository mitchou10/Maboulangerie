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
