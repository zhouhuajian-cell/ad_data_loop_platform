import { createRouter, createWebHistory } from "vue-router";
import WorkbenchView from "./views/WorkbenchView.vue";
import TaskCenterView from "./views/TaskCenterView.vue";

export default createRouter({
  history: createWebHistory("/v2/"),
  routes: [
    { path: "/", redirect: "/warehouse" },
    {
      path: "/cleaning",
      name: "cleaning",
      beforeEnter:to=>to.query.tab==="clips"||to.query.tab==="analytics"?{path:"/warehouse",query:{...to.query,tab:to.query.tab==="clips"?"clips":"real"}}:true,
      component: () => import("./views/DataCleaningView.vue"),
    },
    { path: "/workbench", name: "workbench", component: WorkbenchView },
    { path: "/tasks", name: "tasks", component: TaskCenterView },
    {
      path: "/delivery",
      name: "delivery",
      redirect: to=>({path:"/tasks",query:{...to.query,delivery:"1"}}),
    },
    {
      path: "/warehouse",
      name: "warehouse",
      component: () => import("./views/WarehouseView.vue"),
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
