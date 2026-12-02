import "@gouvfr/dsfr/dist/dsfr.min.css";
import "@gouvfr/dsfr/dist/utility/icons/icons-system/icons-system.min.css";
import VueDsfr from "@gouvminint/vue-dsfr";
import { createApp } from "vue";

import App from "./App.vue";

const app = createApp(App);
app.use(VueDsfr);
app.mount("#app");
