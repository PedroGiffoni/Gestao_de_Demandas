import { queryOptions } from "@tanstack/react-query";
import { api } from "./api";
import type { Sprint } from "./types";

export function sprintListQuery(boardId: number | undefined) {
  return queryOptions({
    queryKey: ["sprints", boardId],
    queryFn: () => api<Sprint[]>("/sprints"),
  });
}
