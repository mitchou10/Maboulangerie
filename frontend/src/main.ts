import "@gouvfr/dsfr/dist/dsfr.min.css";
import "@gouvfr/dsfr/dist/utility/icons/icons-system/icons-system.min.css";
import VueDsfr from "@gouvminint/vue-dsfr";
import { createApp } from "vue";

import App from "./App.vue";
import { router } from "./router";
import { useAuth } from "@/composables/useAuth";

const app = createApp(App);
app.use(VueDsfr);

// Awaited before the router's first navigation runs, so its guards (requiresAuth/requiresAdmin)
// already know whether a session is active instead of racing the /api/auth/me request.
useAuth()
  .fetchProfile()
  .finally(() => {
    app.use(router);
    app.mount("#app");
  });
