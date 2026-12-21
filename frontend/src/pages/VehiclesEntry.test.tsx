// @vitest-environment jsdom
// An old bookmark of the Vehicles "Tracking" tab lands on the Vehicle tracking page; the plain register is untouched.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { VehiclesEntry } from "./VehiclesEntry";

vi.mock("./Vehicles", () => ({ Vehicles: () => <div>register-page</div> }));
afterEach(cleanup);

const at = (path: string) => render(
  <MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/vehicles" element={<VehiclesEntry />} /><Route path="/vehicle-tracking" element={<div>tracking-page</div>} />
  </Routes></MemoryRouter>);

describe("VehiclesEntry", () => {
  it("sends the old Tracking tab address to the Vehicle tracking page", () => {
    at("/vehicles?view=tracking");
    expect(screen.getByText("tracking-page")).toBeTruthy();
  });
  it("leaves the register alone, with or without other filters", () => {
    at("/vehicles?unit=u1&q=hilux");
    expect(screen.getByText("register-page")).toBeTruthy();
  });
});
