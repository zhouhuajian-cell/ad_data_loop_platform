import { createRouter, createWebHistory } from "vue-router";
import TaskCenterView from "./views/TaskCenterView.vue";

export default createRouter({
  history: createWebHistory("/v2/"),
  routes: [
    { path: "/", redirect: "/tasks" },
    { path: "/tasks", name: "tasks", component: TaskCenterView },
  ],
});
