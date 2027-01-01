import type {WorkspaceSelection} from "./storage.ts";

type Draft = {version: number; source: string};

// Candidate-only database. The original workspace, history and pending data
// remain read-only. Never accept a path or an experiment name from the caller.
export function draftStorage(selection: WorkspaceSelection, digest: string) {
  const binding = selection.resolve(digest);
  const path = binding.editable_files[0];
  const key = [selection.keysFor(binding).primary, binding.experiment, binding.revision];
  function validate(source: string) {
    if (typeof source !== "string") throw Error("Invalid draft");
    selection.requestFor(binding, "workspace-validation", binding.limits.timeout_ms, source);
  }

  function transact(write?: {source: string; expected: number}): Promise<Draft | null> {
    return new Promise((resolve, reject) => {
      const open = indexedDB.open("forgelab-web-next-drafts", 1);
      open.onupgradeneeded = () => open.result.createObjectStore("drafts");
      open.onerror = () => reject(open.error);
      let blocked = false;
      open.onblocked = () => {
        blocked = true;
        reject(Error("Draft storage blocked"));
      };
      open.onsuccess = () => {
        const db = open.result;
        try {
          if (blocked) return;
          const tx = db.transaction("drafts", write ? "readwrite" : "readonly");
          let result: Draft | null = null;
          let failure: unknown;
          // A successful put is provisional until the transaction commits.
          tx.oncomplete = () => resolve(result);
          tx.onabort = () => reject(failure ?? tx.error ?? Error("Draft transaction aborted"));
          const table = tx.objectStore("drafts");
          const request = table.get(key);
          request.onsuccess = () => {
            try {
              const old = request.result;
              if (old !== undefined) {
                if (!old || old.path !== path || !Number.isSafeInteger(old.version) || old.version < 1)
                  throw Error("Invalid saved draft");
                validate(old.source);
                result = {source: old.source, version: old.version};
              }
              if (!write) return;
              const version = result?.version ?? 0;
              if (version !== write.expected || version === Number.MAX_SAFE_INTEGER)
                throw Error("Draft version conflict");
              result = {source:write.source, version:version + 1};
              table.put({...result, path}, key);
            } catch (error) {
              failure = error;
              tx.abort();
            }
          };
        } catch (error) {
          reject(error);
        } finally {
          db.close();
        }
      };
    });
  }
  return {
    read: () => transact(),
    async save(source: string, expected: number) {
      validate(source);
      const saved = await transact({source, expected});
      return saved!.version;
    }
  };
}
