import { afterEach, describe, expect, it, vi } from "vitest";

import { useAuth } from "./useAuth";

describe("useAuth", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("redirects the browser to the backend's login route", () => {
    const location = { href: "", pathname: "/dashboard" };
    vi.stubGlobal("location", location);

    useAuth().login();

    expect(location.href).toBe("/api/auth/login?redirect=%2Fdashboard");
  });

  it("starts unauthenticated with no profile fetched", () => {
    const { isAuthenticated, profile } = useAuth();

    expect(isAuthenticated.value).toBe(false);
    expect(profile.value).toBeNull();
  });
});
