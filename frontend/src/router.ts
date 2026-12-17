import { createRouter, createWebHistory } from "vue-router";
import TaskCenterView from "./views/TaskCenterView.vue";
import ResultView from "./views/ResultView.vue";

export default createRouter({
  history: createWebHistory("/v2/"),
  routes: [
    { path: "/", redirect: "/tasks" },
    { path: "/tasks", name: "tasks", component: TaskCenterView },
    { path: "/results/:job", name: "result", component: ResultView },
  ],
});
