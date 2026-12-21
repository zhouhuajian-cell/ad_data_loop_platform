import { createRouter, createWebHistory } from "vue-router";
import WorkbenchView from "./views/WorkbenchView.vue";
import TaskCenterView from "./views/TaskCenterView.vue";

const router=createRouter({
  history: createWebHistory("/v2/"),
  routes: [
    { path: "/", redirect: "/warehouse" },
    {
      path: "/cleaning",
      name: "cleaning",
      component: () => import("./views/DataCleaningView.vue"),
    },
    { path: "/workbench/prepare", component: () => import("./views/ProductionPreparation.vue") },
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

router.beforeEach(({path,query})=>{
  if(path==="/warehouse" && query.tab==="clips")return {path:"/cleaning",query};
  if(path==="/cleaning"){
    if(query.tab==="analytics")return {path:"/warehouse",query:{...query,tab:"real"}};
    if(query.pool_id || query.selection || query.create || (query.project && !query.tab))
      return {path:"/workbench/prepare",query};
  }
});
export default router;
