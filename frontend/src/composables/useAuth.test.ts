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

  it("maps the realm roles and the Keycloak groups, and defaults them for an older session", async () => {
    const respond = (body: Record<string, unknown>) =>
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => body }),
      );
    const base = {
      user_id: "u1",
      email: "jean@example.com",
      first_name: "Jean",
      last_name: "Boulanger",
      roles: ["employe"],
      is_admin: false,
      email_verified: true,
    };
    const { fetchProfile, profile } = useAuth();

    respond({ ...base, realm_roles: ["mirai-staff"], keycloak_groups: ["/mirai/team"] });
    await fetchProfile();
    expect(profile.value).toMatchObject({
      realmRoles: ["mirai-staff"],
      keycloakGroups: ["/mirai/team"],
      emailVerified: true,
    });

    respond(base);
    await fetchProfile();
    expect(profile.value).toMatchObject({ realmRoles: [], keycloakGroups: [] });
  });
});
