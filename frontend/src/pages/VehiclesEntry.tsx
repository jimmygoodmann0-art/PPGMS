import { Navigate, useSearchParams } from "react-router-dom";
import { Vehicles } from "./Vehicles";

/** Tracking used to be a tab of the Vehicles page (/vehicles?view=tracking). It is now its own page, so old links and bookmarks still land there. */
export function VehiclesEntry() {
  const [sp] = useSearchParams();
  return sp.get("view") === "tracking" ? <Navigate to="/vehicle-tracking" replace /> : <Vehicles />;
}
