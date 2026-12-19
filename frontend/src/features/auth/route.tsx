import type { FeatureRoute } from "@/lib/features";
import { People } from "./People";

const route: FeatureRoute = {
  path: "/people",
  to: "/people",
  label: "People",
  capability: { area: "directory", action: "write" },
  element: <People />,
};

export default route;
