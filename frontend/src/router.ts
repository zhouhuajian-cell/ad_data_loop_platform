import { createMemoryHistory, createRouter, createWebHistory } from "vue-router";

const router=createRouter({
  history: typeof window === "undefined" ? createMemoryHistory("/v2/") : createWebHistory("/v2/"),
  routes: [
    { path: "/requirements", name: "requirements", component: () => import("./views/RequirementsView.vue") },
    {
      path: "/", name: "home",
      component: () => import("./views/CenterView.vue"),
    },
    ...["/mining", "/simulation", "/quality", "/delivery-center"].map(path => ({
      path, component: () => import("./views/CenterView.vue"),
    })),
    {
      path: "/cleaning",
      name: "cleaning",
      component: () => import("./views/DataCleaningView.vue"),
    },
    { path: "/workbench/prepare", component: () => import("./views/ProductionPreparation.vue") },
    { path: "/workbench", name: "workbench", component: () => import("./views/WorkbenchView.vue") },
    { path: "/tasks", name: "tasks", component: () => import("./views/TaskCenterView.vue") },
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

router.beforeEach(({path,query,hash})=>{
  if(path === "/" && (Object.keys(query).length || hash)) return {path:"/warehouse", query, hash};
  if(path === "/warehouse" && query.tab === "datasets") return {path:"/tasks", query:{...query, output:"1"}, hash};
  if(path==="/warehouse" && query.tab==="clips")return {path:"/cleaning",query,hash};
  if(path==="/cleaning"){
    if(query.tab==="analytics")return {path:"/warehouse",hash,query:{...query,tab:"real"}};
    if(query.pool_id || query.selection || query.create || (query.project && !query.tab))
      return {path:"/workbench/prepare",query,hash};
  }
});
export default router;
