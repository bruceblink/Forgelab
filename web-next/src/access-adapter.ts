export type AccessCapabilities = Readonly<{
  read: boolean;
  run: boolean;
  premium: boolean;
  admin: boolean;
}>;
export type AccessCapability = keyof AccessCapabilities;
type Provider = "guest" | "keylo" | "keystone" | "auth0";
type SessionStatus = "signed_out" | "checking" | "authenticated" | "unavailable" | "denied";

// Structurally compatible with the existing auth snapshot. No tokens, user
// objects, roles or entitlements are needed by this display adapter.
export type AccessSnapshot = Readonly<{
  configured: boolean;
  authenticated: boolean;
  provider: Provider;
  username: string | undefined;
  plan: string;
  capabilities: AccessCapabilities;
  error: string | undefined;
  status?: SessionStatus;
}>;

type AccessSource = {
  getAuthSnapshot(): AccessSnapshot;
  onAuthChange(listener: () => void): () => void;
};

export type AccessView = {
  status: SessionStatus | "local";
  provider: Provider | "unknown";
  username: string | undefined;
  plan: string | undefined;
  publicLocalExperiments: true;
  capabilities: AccessCapabilities;
};

const emptyCapabilities = (): AccessCapabilities => ({read:false,run:false,premium:false,admin:false});

function validCapabilities(value: AccessCapabilities): boolean {
  return typeof value === "object" && value !== null &&
    typeof value.read === "boolean" && typeof value.run === "boolean" &&
    typeof value.premium === "boolean" && typeof value.admin === "boolean";
}

// Only a successful, current Keystone snapshot carries server-calculated
// capabilities. Auth0 identity, role names and plan labels never grant them.
function displayAccess(state: AccessSnapshot): AccessView {
  const provider = state.provider === "keylo" || state.provider === "guest" || state.provider === "keystone" || state.provider === "auth0"
    ? state.provider : "unknown";
  const base: AccessView = {
    status:"unavailable",provider,username:undefined,plan:undefined,
    publicLocalExperiments:true,capabilities:emptyCapabilities()
  };
  if (state.configured === false && provider === "guest" && state.authenticated === false &&
    state.status === undefined && state.error === undefined) return {...base,status:"local"};
  if (state.configured !== true || provider === "guest" || provider === "unknown") return base;
  if (provider === "keystone" || provider === "keylo") {
    if (state.status === "checking" || state.status === "signed_out" ||
      state.status === "unavailable" || state.status === "denied") return {...base,status:state.status};
    if (state.status !== "authenticated") return base;
  } else if (state.status !== undefined) {
    return base;
  }
  if (state.error !== undefined) return base;
  if (state.authenticated === false && provider === "auth0") return {...base,status:"signed_out"};
  if (state.authenticated !== true || typeof state.plan !== "string" ||
    (state.username !== undefined && typeof state.username !== "string")) return base;
  if (provider === "keystone" && !validCapabilities(state.capabilities)) return base;
  return {
    ...base,status:"authenticated",username:state.username,plan:state.plan,
    capabilities:provider === "keystone"
      ? {read:state.capabilities.read,run:state.capabilities.run,premium:state.capabilities.premium,admin:state.capabilities.admin}
      : emptyCapabilities()
  };
}

export function createAccessAdapter(source: AccessSource) {
  const snapshot = (): AccessView => displayAccess(source.getAuthSnapshot());
  return {
    snapshot,
    // Read again at the point of use so revocation or expiry takes effect
    // even when a caller still holds an older display snapshot.
    allows(capability: AccessCapability): boolean {
      if (capability !== "read" && capability !== "run" && capability !== "premium" && capability !== "admin") return false;
      return snapshot().capabilities[capability] === true;
    },
    // Notifications carry a fresh view. The caller owns the returned cleanup.
    subscribe(listener: (view: AccessView) => void): () => void {
      return source.onAuthChange(() => listener(snapshot()));
    }
  };
}
