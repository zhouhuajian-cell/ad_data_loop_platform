import { createRouter, createWebHistory } from "vue-router";
import WorkbenchView from "./views/WorkbenchView.vue";
import TaskCenterView from "./views/TaskCenterView.vue";

export default createRouter({
  history: createWebHistory("/v2/"),
  routes: [
    { path: "/", redirect: "/workbench" },
    {
      path: "/cleaning",
      name: "cleaning",
      component: () => import("./views/DataCleaningView.vue"),
    },
    { path: "/workbench", name: "workbench", component: WorkbenchView },
    { path: "/tasks", name: "tasks", component: TaskCenterView },
    {
      path: "/delivery",
      name: "delivery",
      component: () => import("./views/DeliveryView.vue"),
    },
    {
      path: "/library",
      name: "library",
      component: () => import("./views/AssetLibraryView.vue"),
    },
    {
      path: "/studio",
      name: "studio",
      component: () => import("./views/AssetStudioView.vue"),
    },
    {
      path: "/settings",
      name: "settings",
      component: () => import("./views/SystemSettingsView.vue"),
    },
    {
      path: "/results/:job",
      name: "result",
      component: () => import("./views/ResultView.vue"),
    },
    {
      path: "/quality/:job",
      name: "quality",
      component: () => import("./views/QualityReportView.vue"),
    },
  ],
});
