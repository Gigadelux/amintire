import { abbreviatePath } from "../lib/platform";
import { useApp } from "../state/AppContext";

export function Onboarding() {
  const { recentVaults, openVault, pickAndOpenVault, isOpeningVault } = useApp();

  return (
    <main className="onboard">
      <div className="onboard-inner">
        <img src="/logo.svg" alt="Amintire" />
        <h2>Give your agents a memory</h2>
        <p>
          Pick a folder for your memories. Each top-level folder is one agent&apos;s memory space.
          Everything stays on this Mac, and you can back it up to GitHub with one click.
        </p>
        <button
          type="button"
          className="primary"
          disabled={isOpeningVault}
          onClick={() => void pickAndOpenVault()}
        >
          {isOpeningVault && <span className="spinner" aria-hidden="true" />}
          <span>Choose a folder…</span>
        </button>

        {recentVaults.length > 0 && (
          <div className="onboard-recent" aria-label="Recent vaults">
            {recentVaults.map((vPath, idx) => (
              <button
                key={vPath}
                type="button"
                className="onboard-recent-btn"
                disabled={isOpeningVault}
                onClick={() => void openVault(vPath)}
                title={vPath}
              >
                {idx === 0 ? `recent: ${abbreviatePath(vPath)}` : abbreviatePath(vPath)}
              </button>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
