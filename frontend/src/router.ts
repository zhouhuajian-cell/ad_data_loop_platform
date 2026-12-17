import { createRouter, createWebHistory } from "vue-router";
import TaskCenterView from "./views/TaskCenterView.vue";
import ResultView from "./views/ResultView.vue";
import WorkbenchView from "./views/WorkbenchView.vue";
import QualityReportView from "./views/QualityReportView.vue";
import AssetLibraryView from "./views/AssetLibraryView.vue";
import DeliveryView from "./views/DeliveryView.vue";

export default createRouter({
  history: createWebHistory("/v2/"),
  routes: [
    { path: "/", redirect: "/tasks" },
    { path: "/tasks", name: "tasks", component: TaskCenterView },
    { path: "/results/:job", name: "result", component: ResultView },
    { path: "/workbench", name: "workbench", component: WorkbenchView },
    { path: "/quality/:job", name: "quality", component: QualityReportView },
    { path: "/library", name: "library", component: AssetLibraryView },
    { path: "/delivery", name: "delivery", component: DeliveryView },
  ],
});
