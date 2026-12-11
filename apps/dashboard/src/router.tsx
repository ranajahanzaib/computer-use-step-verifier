/* eslint react-refresh/only-export-components: off */
import {
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
} from "@tanstack/react-router";
import { lazy, Suspense } from "react";

import { AppLayout } from "@/layout";

const OverviewPage = lazy(() =>
  import("@/pages/overview").then((module) => ({
    default: module.OverviewPage,
  })),
);
const EscalationsPage = lazy(() =>
  import("@/pages/escalations").then((module) => ({
    default: module.EscalationsPage,
  })),
);
const PoliciesPage = lazy(() =>
  import("@/pages/policies").then((module) => ({
    default: module.PoliciesPage,
  })),
);
const EvidencePage = lazy(() =>
  import("@/pages/evidence").then((module) => ({
    default: module.EvidencePage,
  })),
);
const ArchitecturePage = lazy(() =>
  import("@/pages/architecture").then((module) => ({
    default: module.ArchitecturePage,
  })),
);

function withLoading(
  Component: React.LazyExoticComponent<() => React.JSX.Element>,
) {
  return () => (
    <Suspense
      fallback={
        <div className="py-12 text-center text-xs text-slate-500">
          Loading view…
        </div>
      }
    >
      <Component />
    </Suspense>
  );
}

const rootRoute = createRootRoute({
  component: () => (
    <AppLayout>
      <Outlet />
    </AppLayout>
  ),
});
const overviewRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/",
  component: withLoading(OverviewPage),
});
const escalationsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/escalations",
  component: withLoading(EscalationsPage),
});
const policiesRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/policies",
  component: withLoading(PoliciesPage),
});
const evidenceRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/evidence",
  component: withLoading(EvidencePage),
});
const architectureRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/architecture",
  component: withLoading(ArchitecturePage),
});

const routeTree = rootRoute.addChildren([
  overviewRoute,
  escalationsRoute,
  policiesRoute,
  evidenceRoute,
  architectureRoute,
]);

export const router = createRouter({ routeTree, defaultPreload: "intent" });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
