import {createAccessAdapter, type AccessSnapshot} from "./access-adapter.ts";

type Identity = {
  getAuthSnapshot(): AccessSnapshot;
  onAuthChange(listener: () => void): () => void;
  initializeAuth(): Promise<unknown>;
  login(): Promise<unknown>;
  logout(): void;
};

export function mountAccount(panel: HTMLElement, identity: Identity): () => void {
  const access = createAccessAdapter(identity);
  const status = document.createElement("p");
  status.setAttribute("role","status");
  status.style.overflowWrap = "anywhere";
  const permissions = document.createElement("p");
  const action = document.createElement("button");
  action.type = "button";
  action.className = "btn";
  panel.append(status, permissions, action);
  let disposed = false;
  let pending = false;
  let failed = false;

  function render(): void {
    if (disposed) return;
    const view = access.snapshot();
    const error = identity.getAuthSnapshot().error;
    const retryLogout = error === "logout_unconfirmed";
    const messages = {
      local:"Guest · Sign-in is not configured.",
      checking:"Checking your session…",
      signed_out:error === "session_expired" ? "Session expired. Sign in again or continue as a guest." : "Guest · Public labs available",
      authenticated:(view.username || "Member") + " · " + view.plan,
      denied:"Sign-in not completed. You can retry or continue as a guest.",
      unavailable:retryLogout ? "Sign-out not confirmed." : error === "popup_blocked"
        ? "Login window blocked." : "Identity service unavailable."
    };
    status.textContent = failed ? "Account action failed. Please retry." : messages[view.status];
    permissions.textContent = "";
    if (view.status === "authenticated" && !failed) {
      const labels = {read:"Read",run:"Run",premium:"Premium",admin:"Administrator"};
      const enabled = (Object.keys(labels) as Array<keyof typeof labels>)
        .filter(key => view.capabilities[key]).map(key => labels[key]);
      permissions.textContent = view.provider === "keylo"
        ? "Signing out of ForgeLab does not sign you out of other Keylo apps."
        : enabled.length ? enabled.join(" · ") : "Public labs only";
    }
    action.hidden = view.status === "local";
    action.disabled = pending || view.status === "checking";
    action.textContent = retryLogout ? "Retry sign out" : view.status === "authenticated" ? "Sign out of ForgeLab"
      : view.status === "checking" ? "Checking…" : view.status === "unavailable" && error !== "popup_blocked"
        ? "Retry" : "Sign in with Keylo";
  }

  action.onclick = async () => {
    if (pending || disposed) return;
    const view = access.snapshot();
    const error = identity.getAuthSnapshot().error;
    if (view.status === "checking" || view.status === "local") return;
    pending = true;
    failed = false;
    render();
    try {
      if (view.status === "authenticated" || error === "logout_unconfirmed") await identity.logout();
      else if (view.provider !== "keylo" && view.status === "unavailable" && error !== "popup_blocked") await identity.initializeAuth();
      else await identity.login();
    } catch { failed = true; }
    finally { pending = false; render(); }
  };
  const unsubscribe = access.subscribe(() => {failed = false; render()});
  render();
  return () => { disposed = true; action.onclick = null; unsubscribe(); };
}
