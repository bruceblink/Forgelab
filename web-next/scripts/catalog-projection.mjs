// Only display fields leave the existing product wiring. No runtime capability
// (Worker, supervisor, request builder, credentials, storage handles) is exported.
export function projectCatalog(registry, workspaces, declarations) {
  const byIdentity = new Map();
  for (const entry of declarations) {
    const key = JSON.stringify([entry.experiment, entry.revision]);
    if (byIdentity.has(key)) throw new Error("Duplicate declaration");
    byIdentity.set(key, entry);
  }
  if (registry.length !== byIdentity.size) throw new Error("Declaration/registry count mismatch");
  const seen = new Set();
  return registry.map(binding => {
    const key = JSON.stringify([binding.experiment, binding.revision]);
    const declaration = byIdentity.get(key);
    if (!declaration || seen.has(key) || workspaces.resolve(binding.manifest_sha256) !== binding) {
      throw new Error("Declaration/registry identity mismatch");
    }
    seen.add(key);
    if (JSON.stringify(binding.editable_files) !== JSON.stringify(declaration.editable_files)
        || ["repository", "commit", "tree", "stage_tag"].some(k => binding.source[k] !== declaration.source[k])) {
      throw new Error("Declaration/registry provenance or edit scope mismatch");
    }
    return {
      experiment: binding.experiment, revision: binding.revision,
      digest: binding.manifest_sha256, title: declaration.title,
      description: declaration.description, editableFiles: [...binding.editable_files],
      checkCount: binding.checks.length, source: {repository: binding.source.repository, commit: binding.source.commit, tree: binding.source.tree, stage_tag: binding.source.stage_tag}
    };
  });
}
